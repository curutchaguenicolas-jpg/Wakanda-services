"""
API Gateway - Punto de entrada unificado con circuit breaker y balanceo
Puerto: 8080
"""
import sys
sys.path.append('/app/shared')

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any
import httpx
from datetime import datetime
import logging
from circuitbreaker import circuit
from service_base import ServiceRegistry, setup_tracing, REQUEST_COUNT
import uvicorn
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Wakanda API Gateway", version="1.0.0")

# Configuración
REGISTRY_URL = os.getenv("REGISTRY_URL", "http://service-registry:8000")
JAEGER_HOST = os.getenv("JAEGER_HOST", "jaeger")

registry_client = ServiceRegistry(REGISTRY_URL)


@app.on_event("startup")
async def startup():
    logger.info("🚀 Iniciando API Gateway")
    setup_tracing("api-gateway", JAEGER_HOST)


@app.get("/")
async def root():
    return {
        "service": "Wakanda API Gateway",
        "status": "operational",
        "version": "1.0.0",
        "endpoints": {
            "traffic": "/api/traffic/*",
            "energy": "/api/energy/*",
            "water": "/api/water/*",
            "waste": "/api/waste/*",
            "security": "/api/security/*",
            "status": "/api/status"
        }
    }


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "api-gateway"}


@circuit(failure_threshold=3, recovery_timeout=30, expected_exception=httpx.HTTPError)
async def call_service_with_circuit_breaker(service_name: str, endpoint: str, method: str = "GET", json_data: Optional[dict] = None) -> Dict[Any, Any]:
    """Llamar a un servicio con circuit breaker"""
    service_url = await registry_client.discover(service_name)
    if not service_url:
        raise HTTPException(status_code=503, detail=f"Service {service_name} not available")
    
    url = f"{service_url}{endpoint}"
    logger.info(f"🔄 Llamando a {service_name}: {url}")
    
    async with httpx.AsyncClient(timeout=10.0) as client:
        if method == "GET":
            response = await client.get(url)
        elif method == "POST":
            response = await client.post(url, json=json_data)
        elif method == "PATCH":
            response = await client.patch(url, json=json_data)
        else:
            response = await client.request(method, url, json=json_data)
        
        response.raise_for_status()
        REQUEST_COUNT.labels(method=method, endpoint=endpoint, status="200").inc()
        return response.json()


async def safe_call_service(service_name: str, endpoint: str, method: str = "GET", json_data: Optional[dict] = None):
    """Wrapper seguro con fallback"""
    try:
        return await call_service_with_circuit_breaker(service_name, endpoint, method, json_data)
    except Exception as e:
        logger.error(f"❌ Error llamando a {service_name}: {e}")
        REQUEST_COUNT.labels(method=method, endpoint=endpoint, status="error").inc()
        return {
            "status": "service_unavailable",
            "service": service_name,
            "error": str(e),
            "fallback": True,
            "message": f"El servicio {service_name} no está disponible temporalmente"
        }


# ==================== TRAFFIC ENDPOINTS ====================

@app.get("/api/traffic/status")
async def traffic_status():
    return await safe_call_service("gestion-trafico", "/traffic/status")


@app.get("/api/traffic/status/{intersection_id}")
async def traffic_intersection_status(intersection_id: str):
    return await safe_call_service("gestion-trafico", f"/traffic/status/{intersection_id}")


@app.post("/api/traffic/adjust")
async def traffic_adjust(data: dict):
    return await safe_call_service("gestion-trafico", "/traffic/adjust", "POST", data)


# ==================== ENERGY ENDPOINTS ====================

@app.get("/api/energy/grid")
async def energy_grid():
    return await safe_call_service("gestion-energia", "/energy/grid")


@app.post("/api/energy/report")
async def energy_report(data: dict):
    return await safe_call_service("gestion-energia", "/energy/report", "POST", data)


@app.get("/api/energy/meters")
async def energy_meters():
    return await safe_call_service("gestion-energia", "/energy/meters")


# ==================== WATER ENDPOINTS ====================

@app.get("/api/water/pressure")
async def water_pressure():
    return await safe_call_service("gestion-agua", "/water/pressure")


@app.get("/api/water/pressure/{sector}")
async def water_sector_pressure(sector: str):
    return await safe_call_service("gestion-agua", f"/water/pressure/{sector}")


@app.post("/api/water/leak_alert")
async def water_leak_alert(data: dict):
    return await safe_call_service("gestion-agua", "/water/leak_alert", "POST", data)


@app.get("/api/water/leaks")
async def water_leaks():
    return await safe_call_service("gestion-agua", "/water/leaks")


# ==================== WASTE ENDPOINTS ====================

@app.get("/api/waste/containers")
async def waste_containers():
    return await safe_call_service("gestion-residuos", "/waste/containers")


@app.get("/api/waste/containers/{container_id}")
async def waste_container(container_id: str):
    return await safe_call_service("gestion-residuos", f"/waste/containers/{container_id}")


@app.post("/api/waste/request_pickup")
async def waste_request_pickup(data: dict):
    return await safe_call_service("gestion-residuos", "/waste/request_pickup", "POST", data)


@app.get("/api/waste/statistics")
async def waste_statistics():
    return await safe_call_service("gestion-residuos", "/waste/statistics")


# ==================== SECURITY ENDPOINTS ====================

@app.post("/api/security/alert")
async def security_alert(data: dict):
    return await safe_call_service("seguridad-vigilancia", "/security/alert", "POST", data)


@app.get("/api/security/events")
async def security_events(status: Optional[str] = None, zone_id: Optional[str] = None):
    endpoint = "/security/events"
    params = []
    if status:
        params.append(f"status={status}")
    if zone_id:
        params.append(f"zone_id={zone_id}")
    if params:
        endpoint += "?" + "&".join(params)
    
    return await safe_call_service("seguridad-vigilancia", endpoint)


@app.get("/api/security/zones")
async def security_zones():
    return await safe_call_service("seguridad-vigilancia", "/security/zones")


# ==================== COMPOSITE ENDPOINTS ====================

@app.get("/api/status")
async def get_overall_status():
    """Obtener estado general de todos los servicios"""
    services = ["gestion-trafico", "gestion-energia", "gestion-agua", "gestion-residuos", "seguridad-vigilancia"]
    
    results = {}
    for service in services:
        try:
            service_url = await registry_client.discover(service)
            if service_url:
                async with httpx.AsyncClient(timeout=3.0) as client:
                    response = await client.get(f"{service_url}/health")
                    results[service] = {
                        "status": "online",
                        "url": service_url,
                        "response": response.json()
                    }
            else:
                results[service] = {"status": "not_found"}
        except Exception as e:
            results[service] = {"status": "offline", "error": str(e)}
    
    return {
        "timestamp": datetime.now().isoformat(),
        "gateway": "operational",
        "services": results
    }


@app.get("/api/dashboard")
async def get_dashboard_data():
    """Obtener datos para dashboard"""
    traffic = await safe_call_service("gestion-trafico", "/traffic/status")
    energy = await safe_call_service("gestion-energia", "/energy/grid")
    water = await safe_call_service("gestion-agua", "/water/pressure")
    waste = await safe_call_service("gestion-residuos", "/waste/containers")
    security = await safe_call_service("seguridad-vigilancia", "/security/zones")
    
    return {
        "timestamp": datetime.now().isoformat(),
        "traffic": traffic,
        "energy": energy,
        "water": water,
        "waste": waste,
        "security": security
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)