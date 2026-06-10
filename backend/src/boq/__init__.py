"""AI-Native Construction Platform backend (IFC → Quantity Takeoff → BOQ).

Layered per Clean Architecture (see wiki/adr/ADR-001):
  domain/         framework-free entities, value objects, domain services
  application/    use cases, DTOs, ports (interfaces)
  infrastructure/ adapters: persistence, parsing, storage, external clients
  presentation/   FastAPI routers and wiring
  core/           cross-cutting: config, logging, observability, errors
"""

__version__ = "0.1.0"
