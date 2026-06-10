import { useEffect, useRef, useState } from "react"
import * as THREE from "three"
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js"
import { IfcAPI } from "web-ifc"

import { Spinner } from "@/components/ui/spinner"
import { api } from "@/lib/api"

interface PickedInfo {
  expressID: number
  ifcType: string
  name: string | null
  globalId: string | null
}

/** web-ifc streams interleaved [px,py,pz, nx,ny,nz] vertices; split into three.js attributes. */
function buildGeometry(vertexData: Float32Array, indexData: Uint32Array): THREE.BufferGeometry {
  const geometry = new THREE.BufferGeometry()
  const count = vertexData.length / 6
  const positions = new Float32Array(count * 3)
  const normals = new Float32Array(count * 3)
  for (let i = 0; i < count; i++) {
    positions[i * 3] = vertexData[i * 6]
    positions[i * 3 + 1] = vertexData[i * 6 + 1]
    positions[i * 3 + 2] = vertexData[i * 6 + 2]
    normals[i * 3] = vertexData[i * 6 + 3]
    normals[i * 3 + 1] = vertexData[i * 6 + 4]
    normals[i * 3 + 2] = vertexData[i * 6 + 5]
  }
  geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3))
  geometry.setAttribute("normal", new THREE.BufferAttribute(normals, 3))
  geometry.setIndex(new THREE.BufferAttribute(new Uint32Array(indexData), 1))
  return geometry
}

const ISSUE_COLOR = "#dc2626" // open-issue elements override the progress color
const NEUTRAL_COLOR = "#d1d5db" // elements with no zone data

type HeatmapProps = {
  colorByGuid?: Record<string, string>
  issueGuids?: string[]
}

/** Recolor meshes in place by their IFC GlobalId (progress palette; red for open-issue elements).
 * Mutates the real per-mesh material (kept in userData.baseMaterial while a mesh is highlighted). */
function applyHeatmapColors(
  guidToMeshes: Map<string, THREE.Mesh[]>,
  colorByGuid: Record<string, string>,
  issueGuids: string[],
): void {
  const issueSet = new Set(issueGuids)
  for (const [guid, meshes] of guidToMeshes) {
    const hex = issueSet.has(guid) ? ISSUE_COLOR : (colorByGuid[guid] ?? NEUTRAL_COLOR)
    for (const mesh of meshes) {
      const base = mesh.userData.baseMaterial as THREE.MeshLambertMaterial | undefined
      const target = base ?? (mesh.material as THREE.MeshLambertMaterial)
      if (target?.color) {
        target.color.set(hex)
        target.opacity = 1
        target.transparent = false
        target.needsUpdate = true
      }
    }
  }
}

function createRenderer(): THREE.WebGLRenderer | null {
  try {
    return new THREE.WebGLRenderer({ antialias: true })
  } catch {
    return null
  }
}

function readElement(ifcApi: IfcAPI, modelID: number, expressID: number): PickedInfo {
  const info: PickedInfo = { expressID, ifcType: "Element", name: null, globalId: null }
  if (modelID === -1 || expressID < 0) return info
  try {
    const line = ifcApi.GetLine(modelID, expressID) as {
      type?: number
      Name?: { value?: string } | null
      GlobalId?: { value?: string } | null
    }
    info.name = line.Name?.value ?? null
    info.globalId = line.GlobalId?.value ?? null
    const typed = ifcApi as unknown as { GetNameFromTypeCode?: (t: number) => string }
    if (typeof line.type === "number" && typeof typed.GetNameFromTypeCode === "function") {
      info.ifcType = typed.GetNameFromTypeCode(line.type) || "Element"
    }
  } catch {
    /* keep defaults — properties are best-effort */
  }
  return info
}

export function IfcViewer({ modelId, colorByGuid, issueGuids }: { modelId: string } & HeatmapProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading")
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [picked, setPicked] = useState<PickedInfo | null>(null)
  // Latest colors, read by the load effect (deps [modelId]) without forcing a model reload.
  const colorRef = useRef<HeatmapProps>({ colorByGuid, issueGuids })
  colorRef.current = { colorByGuid, issueGuids }
  const guidToMeshesRef = useRef<Map<string, THREE.Mesh[]> | null>(null)

  useEffect(() => {
    const maybeContainer = containerRef.current
    if (!maybeContainer) return undefined
    const container = maybeContainer

    const maybeRenderer = createRenderer()
    if (!maybeRenderer) {
      setErrorMsg("WebGL is not available in this browser.")
      setStatus("error")
      return undefined
    }
    const renderer = maybeRenderer

    let disposed = false
    let raf = 0
    let modelID = -1
    const ifcApi = new IfcAPI()
    const idByMesh = new Map<THREE.Object3D, number>()
    const raycaster = new THREE.Raycaster()
    const pointer = new THREE.Vector2()
    let highlighted: THREE.Mesh | null = null
    const highlightMaterial = new THREE.MeshLambertMaterial({ color: 0x2563eb })

    const scene = new THREE.Scene()
    scene.background = new THREE.Color(0xf3f4f6)
    const camera = new THREE.PerspectiveCamera(60, 1, 0.1, 1e6)
    renderer.setPixelRatio(window.devicePixelRatio)
    container.appendChild(renderer.domElement)
    const controls = new OrbitControls(camera, renderer.domElement)
    controls.enableDamping = true

    scene.add(new THREE.AmbientLight(0xffffff, 0.9))
    const keyLight = new THREE.DirectionalLight(0xffffff, 1.1)
    keyLight.position.set(8, 12, 6)
    scene.add(keyLight)
    const fillLight = new THREE.DirectionalLight(0xffffff, 0.5)
    fillLight.position.set(-6, -4, -8)
    scene.add(fillLight)

    function resize() {
      const w = container.clientWidth || 600
      const h = 480
      // updateStyle (default true) must stay on so the canvas CSS size matches the container —
      // otherwise the canvas renders at full buffer size, overflows, and the model looks off-centre.
      renderer.setSize(w, h)
      camera.aspect = w / h
      camera.updateProjectionMatrix()
    }
    resize()
    const resizeObserver = new ResizeObserver(resize)
    resizeObserver.observe(container)

    function onClick(event: MouseEvent) {
      const rect = renderer.domElement.getBoundingClientRect()
      pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1
      pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1
      raycaster.setFromCamera(pointer, camera)
      const hit = raycaster
        .intersectObjects(scene.children, true)
        .find((intersection) => idByMesh.has(intersection.object))
      if (highlighted) {
        const base = highlighted.userData.baseMaterial as THREE.Material | undefined
        if (base) highlighted.material = base
        highlighted = null
      }
      if (!hit) {
        setPicked(null)
        return
      }
      const mesh = hit.object as THREE.Mesh
      mesh.userData.baseMaterial = mesh.material
      mesh.material = highlightMaterial
      highlighted = mesh
      setPicked(readElement(ifcApi, modelID, idByMesh.get(mesh) ?? -1))
    }
    renderer.domElement.addEventListener("click", onClick)

    async function setup() {
      try {
        ifcApi.SetWasmPath("/", true)
        await ifcApi.Init()
        if (disposed) return
        const buffer = await api.getModelFile(modelId)
        if (disposed) return
        // COORDINATE_TO_ORIGIN recentres georeferenced models near (0,0,0); without it large base
        // coordinates blow out float32 precision and the model renders far off-screen.
        modelID = ifcApi.OpenModel(new Uint8Array(buffer), { COORDINATE_TO_ORIGIN: true })

        const root = new THREE.Group()
        ifcApi.StreamAllMeshes(modelID, (flatMesh) => {
          for (let i = 0; i < flatMesh.geometries.size(); i++) {
            const placed = flatMesh.geometries.get(i)
            const geom = ifcApi.GetGeometry(modelID, placed.geometryExpressID)
            const vertices = ifcApi.GetVertexArray(geom.GetVertexData(), geom.GetVertexDataSize())
            const indices = ifcApi.GetIndexArray(geom.GetIndexData(), geom.GetIndexDataSize())
            const bufferGeometry = buildGeometry(vertices, indices)
            bufferGeometry.applyMatrix4(new THREE.Matrix4().fromArray(placed.flatTransformation))
            const color = placed.color
            const mesh = new THREE.Mesh(
              bufferGeometry,
              new THREE.MeshLambertMaterial({
                color: new THREE.Color(color.x, color.y, color.z),
                side: THREE.DoubleSide,
                transparent: color.w !== 1,
                opacity: color.w,
              }),
            )
            mesh.userData.expressID = flatMesh.expressID
            idByMesh.set(mesh, flatMesh.expressID)
            root.add(mesh)
            geom.delete()
          }
        })
        scene.add(root)

        // Map IFC GlobalId → its meshes (GetLine once per expressID) so we can color by GUID.
        const guidToMeshes = new Map<string, THREE.Mesh[]>()
        const guidByExpressId = new Map<number, string | null>()
        for (const [object, expressID] of idByMesh) {
          if (!guidByExpressId.has(expressID)) {
            guidByExpressId.set(expressID, readElement(ifcApi, modelID, expressID).globalId)
          }
          const guid = guidByExpressId.get(expressID)
          if (guid) {
            const mesh = object as THREE.Mesh
            const list = guidToMeshes.get(guid)
            if (list) list.push(mesh)
            else guidToMeshes.set(guid, [mesh])
          }
        }
        guidToMeshesRef.current = guidToMeshes
        if (colorRef.current.colorByGuid) {
          applyHeatmapColors(
            guidToMeshes,
            colorRef.current.colorByGuid,
            colorRef.current.issueGuids ?? [],
          )
        }

        const box = new THREE.Box3().setFromObject(root)
        if (!box.isEmpty()) {
          // Frame the bounding sphere in the camera FOV so the model is centred + fully visible.
          const sphere = box.getBoundingSphere(new THREE.Sphere())
          const radius = sphere.radius || 1
          const fov = (camera.fov * Math.PI) / 180
          const distance = (radius / Math.sin(fov / 2)) * 1.15
          const direction = new THREE.Vector3(1, 0.6, 1).normalize()
          camera.position.copy(sphere.center).addScaledVector(direction, distance)
          camera.near = distance / 100
          camera.far = distance * 100
          camera.updateProjectionMatrix()
          controls.target.copy(sphere.center)
          controls.update()
        }
        if (disposed) return
        setStatus("ready")

        const animate = () => {
          if (disposed) return
          controls.update()
          renderer.render(scene, camera)
          raf = requestAnimationFrame(animate)
        }
        animate()
      } catch (err) {
        if (!disposed) {
          setErrorMsg(err instanceof Error ? err.message : "Failed to load the 3D model")
          setStatus("error")
        }
      }
    }
    void setup()

    return () => {
      disposed = true
      guidToMeshesRef.current = null
      cancelAnimationFrame(raf)
      resizeObserver.disconnect()
      renderer.domElement.removeEventListener("click", onClick)
      controls.dispose()
      if (modelID !== -1) {
        try {
          ifcApi.CloseModel(modelID)
        } catch {
          /* already closed */
        }
      }
      scene.traverse((obj) => {
        if (obj instanceof THREE.Mesh) {
          obj.geometry.dispose()
          const material = obj.material
          if (Array.isArray(material)) material.forEach((m) => m.dispose())
          else material.dispose()
        }
      })
      highlightMaterial.dispose()
      renderer.dispose()
      if (renderer.domElement.parentNode === container) container.removeChild(renderer.domElement)
    }
  }, [modelId])

  // Re-apply colors in place when the heatmap data changes (no model reload).
  useEffect(() => {
    if (guidToMeshesRef.current && colorByGuid) {
      applyHeatmapColors(guidToMeshesRef.current, colorByGuid, issueGuids ?? [])
    }
  }, [colorByGuid, issueGuids])

  return (
    <div className="relative">
      <div
        ref={containerRef}
        className="h-[480px] w-full overflow-hidden rounded-md border bg-muted"
      />
      {status === "loading" ? (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center gap-2 text-sm text-muted-foreground">
          <Spinner /> Loading 3D model…
        </div>
      ) : null}
      {status === "error" ? (
        <div className="absolute inset-x-0 top-2 mx-auto w-fit rounded-md border bg-background px-3 py-2 text-sm text-destructive">
          {errorMsg}
        </div>
      ) : null}
      {picked ? (
        <div className="absolute right-2 top-2 max-w-[240px] rounded-md border bg-background/95 p-3 text-xs shadow">
          <p className="font-semibold">{picked.ifcType}</p>
          {picked.name ? <p>{picked.name}</p> : null}
          <p className="mt-1 text-muted-foreground">express #{picked.expressID}</p>
          {picked.globalId ? (
            <p className="mt-1 break-all text-muted-foreground">{picked.globalId}</p>
          ) : null}
        </div>
      ) : null}
      <p className="mt-2 text-xs text-muted-foreground">
        Drag to orbit · scroll to zoom · click an element to inspect. Quantities below are
        server-authoritative.
      </p>
    </div>
  )
}
