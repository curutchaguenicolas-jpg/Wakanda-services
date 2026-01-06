"""
Gestión de Residuos - Microservicio para manejo de contenedores inteligentes
Puerto: 8004
"""
import sys
sys.path.append('/app/shared')

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, List
from datetime import datetime
import random
import asyncio
from service_base import create_service_app, REQUEST_COUNT
import uvicorn

app = create_service_app("gestion-residuos")

# Contenedores inteligentes
containers: Dict[str, dict] = {
    "CNT-001": {
        "location": "Avenida Principal 123",
        "type": "recyclable",
        "fill_level_percent": 45,
        "capacity_liters": 1000,
        "last_emptied": "2025-12-20T08:30:00Z",
        "status": "normal"
    },
    "CNT-002": {
        "location": "Calle Secundaria 456",
        "type": "organic",
        "fill_level_percent": 78,
        "capacity_liters": 1200,
        "last_emptied": "2025-12-19T14:15:00Z",
        "status": "normal"
    },
    "CNT-003": {
        "location": "Plaza Central",
        "type": "general",
        "fill_level_percent": 92,
        "capacity_liters": 800,
        "last_emptied": "2025-12-18T10:00:00Z",
        "status": "full"
    },
    "CNT-004": {
        "location": "Parque Norte",
        "type": "recyclable",
        "fill_level_percent": 23,
        "capacity_liters": 1000,
        "last_emptied": "2025-12-22T09:00:00Z",
        "status": "normal"
    }
}

# Solicitudes de recolección
pickup_requests: List[dict] = []


class PickupRequest(BaseModel):
    container_id: str
    priority: str  # normal, high, urgent


@app.get("/")
async def root():
    return {
        "service": "Gestión de Residuos",
        "status": "operational",
        "total_containers": len(containers),
        "pending_pickups": len([r for r in pickup_requests if r["status"] == "pending"])
    }


@app.get("/waste/containers")
async def get_all_containers():
    """Obtener estado de todos los contenedores"""
    REQUEST_COUNT.labels(method="GET", endpoint="/waste/containers", status="200").inc()
    
    # Actualizar estado basado en nivel de llenado
    for container_id, data in containers.items():
        if data["fill_level_percent"] >= 90:
            data["status"] = "full"
        elif data["fill_level_percent"] >= 75:
            data["status"] = "almost_full"
        else:
            data["status"] = "normal"
    
    full_containers = [c for c in containers.values() if c["status"] == "full"]
    
    return {
        "timestamp": datetime.now().isoformat(),
        "total_containers": len(containers),
        "full_containers": len(full_containers),
        "containers": list(containers.values())
    }


@app.get("/waste/containers/{container_id}")
async def get_container_status(container_id: str):
    """Obtener estado de un contenedor específico"""
    REQUEST_COUNT.labels(method="GET", endpoint="/waste/containers/:id", status="200").inc()
    
    if container_id not in containers:
        raise HTTPException(status_code=404, detail=f"Container {container_id} not found")
    
    data = containers[container_id]
    
    # Calcular días desde último vaciado
    last_emptied = datetime.fromisoformat(data["last_emptied"].replace('Z', '+00:00'))
    days_since_emptied = (datetime.now(last_emptied.tzinfo) - last_emptied).days
    
    needs_pickup = data["fill_level_percent"] >= 80 or days_since_emptied >= 3
    
    return {
        "container_id": container_id,
        **data,
        "days_since_emptied": days_since_emptied,
        "needs_pickup": needs_pickup,
        "timestamp": datetime.now().isoformat()
    }


@app.post("/waste/request_pickup")
async def request_pickup(request: PickupRequest):
    """Solicitar recolección de un contenedor"""
    REQUEST_COUNT.labels(method="POST", endpoint="/waste/request_pickup", status="200").inc()
    
    if request.container_id not in containers:
        raise HTTPException(status_code=404, detail=f"Container {request.container_id} not found")
    
    # Verificar si ya hay una solicitud pendiente
    existing = next((r for r in pickup_requests if r["container_id"] == request.container_id and r["status"] == "pending"), None)
    if existing:
        return {
            "status": "already_requested",
            "request_id": existing["id"],
            "message": "Pickup already requested for this container"
        }
    
    request_data = {
        "id": f"PR-{len(pickup_requests) + 1:05d}",
        "container_id": request.container_id,
        "priority": request.priority,
        "status": "pending",
        "requested_at": datetime.now().isoformat(),
        "estimated_pickup": None
    }
    
    pickup_requests.append(request_data)
    
    return {
        "status": "pickup_requested",
        **request_data
    }


@app.get("/waste/pickups")
async def get_pickup_requests():
    """Obtener todas las solicitudes de recolección"""
    REQUEST_COUNT.labels(method="GET", endpoint="/waste/pickups", status="200").inc()
    
    pending = [r for r in pickup_requests if r["status"] == "pending"]
    
    return {
        "total_requests": len(pickup_requests),
        "pending_requests": len(pending),
        "requests": pickup_requests
    }


@app.patch("/waste/pickup/{request_id}/complete")
async def complete_pickup(request_id: str):
    """Marcar una recolección como completada"""
    REQUEST_COUNT.labels(method="PATCH", endpoint="/waste/pickup/:id/complete", status="200").inc()
    
    request = next((r for r in pickup_requests if r["id"] == request_id), None)
    if not request:
        raise HTTPException(status_code=404, detail=f"Request {request_id} not found")
    
    request["status"] = "completed"
    request["completed_at"] = datetime.now().isoformat()
    
    # Vaciar contenedor
    container_id = request["container_id"]
    if container_id in containers:
        containers[container_id]["fill_level_percent"] = random.randint(0, 15)
        containers[container_id]["last_emptied"] = datetime.now().isoformat()
        containers[container_id]["status"] = "normal"
    
    return {
        "status": "pickup_completed",
        "request_id": request_id,
        "container_id": container_id,
        "completed_at": request["completed_at"]
    }


@app.get("/waste/statistics")
async def get_statistics():
    """Obtener estadísticas de residuos"""
    REQUEST_COUNT.labels(method="GET", endpoint="/waste/statistics", status="200").inc()
    
    total_capacity = sum(c["capacity_liters"] for c in containers.values())
    total_filled = sum(c["capacity_liters"] * c["fill_level_percent"] / 100 for c in containers.values())
    
    by_type = {}
    for container in containers.values():
        waste_type = container["type"]
        if waste_type not in by_type:
            by_type[waste_type] = {"count": 0, "total_capacity": 0, "avg_fill": 0}
        by_type[waste_type]["count"] += 1
        by_type[waste_type]["total_capacity"] += container["capacity_liters"]
    
    for waste_type, stats in by_type.items():
        type_containers = [c for c in containers.values() if c["type"] == waste_type]
        stats["avg_fill"] = sum(c["fill_level_percent"] for c in type_containers) / len(type_containers)
    
    return {
        "timestamp": datetime.now().isoformat(),
        "total_capacity_liters": total_capacity,
        "total_filled_liters": round(total_filled, 2),
        "overall_fill_percentage": round((total_filled / total_capacity) * 100, 2),
        "by_type": by_type
    }


# Simular llenado de contenedores
async def simulate_containers_background():
    """Simular llenado progresivo cada 20 segundos"""
    while True:
        await asyncio.sleep(20)
        for container_id, data in containers.items():
            # Aumentar nivel de llenado gradualmente
            increase = random.uniform(0.5, 3.0)
            data["fill_level_percent"] = min(100, data["fill_level_percent"] + increase)
            
            # Crear solicitud automática si está muy lleno
            if data["fill_level_percent"] >= 85:
                existing = next((r for r in pickup_requests if r["container_id"] == container_id and r["status"] == "pending"), None)
                if not existing:
                    request_data = {
                        "id": f"PR-{len(pickup_requests) + 1:05d}",
                        "container_id": container_id,
                        "priority": "high" if data["fill_level_percent"] >= 95 else "normal",
                        "status": "pending",
                        "requested_at": datetime.now().isoformat(),
                        "estimated_pickup": None
                    }
                    pickup_requests.append(request_data)


@app.on_event("startup")
async def startup_event():
    asyncio.create_task(simulate_containers_background())


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8004)
