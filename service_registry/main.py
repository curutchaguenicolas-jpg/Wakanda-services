"""
Service Registry - Registro y descubrimiento de servicios
Puerto: 8000
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, List, Optional
from datetime import datetime
import logging
import uvicorn
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Wakanda Service Registry", version="1.0.0")

# Almacenamiento en memoria de servicios registrados
services: Dict[str, dict] = {}

# Mapeo de puertos internos a externos
PORT_MAPPING = {
    "service-registry": 8000,
    "gestion-trafico": 8001,
    "gestion-energia": 8002,
    "gestion-agua": 8003,
    "gestion-residuos": 8004,
    "seguridad-vigilancia": 8005,
    "gateway-api": 8080
}


class ServiceRegistration(BaseModel):
    name: str
    url: str
    port: int
    health_check: str


class ServiceInfo(BaseModel):
    name: str
    url: str
    port: int
    health_check: str
    registered_at: str
    last_heartbeat: Optional[str] = None


@app.get("/")
async def root():
    return {
        "service": "Wakanda Service Registry",
        "status": "running",
        "registered_services": len(services)
    }


@app.post("/register")
async def register_service(service: ServiceRegistration):
    """Registrar un nuevo servicio o actualizar uno existente"""
    service_info = {
        "name": service.name,
        "url": service.url,
        "port": service.port,
        "health_check": service.health_check,
        "registered_at": datetime.now().isoformat(),
        "last_heartbeat": datetime.now().isoformat()
    }
    
    services[service.name] = service_info
    logger.info(f"✅ Servicio registrado: {service.name} -> {service.url}")
    
    return {
        "status": "registered",
        "service": service.name,
        "url": service.url
    }


@app.get("/discover/{service_name}")
async def discover_service(service_name: str):
    """Descubrir la URL de un servicio por nombre"""
    if service_name not in services:
        raise HTTPException(status_code=404, detail=f"Service {service_name} not found")
    
    service_info = services[service_name]
    return {
        "name": service_name,
        "url": service_info["url"],
        "port": service_info["port"]
    }


@app.get("/services")
async def list_services():
    """Listar todos los servicios registrados con URLs internas y externas"""
    enriched_services = []
    
    for service_name, service_info in services.items():
        # URL interna (entre contenedores Docker)
        internal_url = service_info["url"]
        
        # URL externa (desde tu navegador)
        external_port = PORT_MAPPING.get(service_name, service_info["port"])
        external_url = f"http://localhost:{external_port}"
        
        enriched_services.append({
            **service_info,
            "internal_url": internal_url,
            "external_url": external_url,
            "external_port": external_port
        })
    
    return {
        "total": len(services),
        "services": enriched_services,
        "note": "Use 'internal_url' for container-to-container communication, 'external_url' for browser/curl access"
    }


@app.delete("/deregister/{service_name}")
async def deregister_service(service_name: str):
    """Eliminar un servicio del registro"""
    if service_name in services:
        del services[service_name]
        logger.info(f"🗑️ Servicio eliminado: {service_name}")
        return {"status": "deregistered", "service": service_name}
    
    raise HTTPException(status_code=404, detail=f"Service {service_name} not found")


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "service-registry",
        "registered_services": len(services)
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
