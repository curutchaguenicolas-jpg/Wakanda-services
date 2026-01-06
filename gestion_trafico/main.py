"""
Gestión de Tráfico - Microservicio para control de semáforos y flujo vehicular
Puerto: 8001
"""
import sys
sys.path.append('/app/shared')

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, List, Optional
from datetime import datetime
import random
import asyncio
from service_base import create_service_app, REQUEST_COUNT, REQUEST_LATENCY
import uvicorn

app = create_service_app("gestion-trafico")

# Simulación de intersecciones
intersecciones: Dict[str, dict] = {
    "I-12": {
        "vehicle_count": 324,
        "average_speed_kmh": 14.2,
        "signal_phase": "NS_GREEN",
        "green_seconds": 45
    },
    "I-34": {
        "vehicle_count": 189,
        "average_speed_kmh": 22.5,
        "signal_phase": "EW_GREEN",
        "green_seconds": 35
    },
    "I-56": {
        "vehicle_count": 412,
        "average_speed_kmh": 8.7,
        "signal_phase": "NS_RED",
        "green_seconds": 60
    }
}


class TrafficAdjustment(BaseModel):
    intersection_id: str
    new_green_seconds: int


@app.get("/")
async def root():
    return {
        "service": "Gestión de Tráfico",
        "status": "operational",
        "intersections": len(intersecciones)
    }


@app.get("/traffic/status")
async def get_traffic_status():
    """Obtener estado general de tráfico"""
    REQUEST_COUNT.labels(method="GET", endpoint="/traffic/status", status="200").inc()
    
    return {
        "timestamp": datetime.now().isoformat(),
        "total_intersections": len(intersecciones),
        "intersections": intersecciones,
        "average_congestion": sum(i["vehicle_count"] for i in intersecciones.values()) / len(intersecciones)
    }


@app.get("/traffic/status/{intersection_id}")
async def get_intersection_status(intersection_id: str):
    """Obtener estado de una intersección específica"""
    REQUEST_COUNT.labels(method="GET", endpoint="/traffic/status/:id", status="200").inc()
    
    if intersection_id not in intersecciones:
        raise HTTPException(status_code=404, detail=f"Intersection {intersection_id} not found")
    
    data = intersecciones[intersection_id]
    
    # Simular recomendación basada en congestión
    recommended_adjustment = None
    if data["vehicle_count"] > 350:
        recommended_adjustment = {"new_green_seconds": data["green_seconds"] + 15}
    elif data["vehicle_count"] < 150:
        recommended_adjustment = {"new_green_seconds": max(30, data["green_seconds"] - 10)}
    
    return {
        "intersection_id": intersection_id,
        "timestamp": datetime.now().isoformat(),
        "vehicle_count": data["vehicle_count"],
        "average_speed_kmh": data["average_speed_kmh"],
        "signal_phase": data["signal_phase"],
        "recommended_adjustment": recommended_adjustment
    }


@app.post("/traffic/adjust")
async def adjust_traffic_signal(adjustment: TrafficAdjustment):
    """Ajustar tiempos de semáforo"""
    REQUEST_COUNT.labels(method="POST", endpoint="/traffic/adjust", status="200").inc()
    
    if adjustment.intersection_id not in intersecciones:
        raise HTTPException(status_code=404, detail=f"Intersection {adjustment.intersection_id} not found")
    
    if not (20 <= adjustment.new_green_seconds <= 120):
        raise HTTPException(status_code=400, detail="Green seconds must be between 20 and 120")
    
    intersecciones[adjustment.intersection_id]["green_seconds"] = adjustment.new_green_seconds
    
    return {
        "status": "adjusted",
        "intersection_id": adjustment.intersection_id,
        "new_green_seconds": adjustment.new_green_seconds,
        "timestamp": datetime.now().isoformat()
    }


@app.post("/traffic/simulate")
async def simulate_sensor_data():
    """Simular datos de sensores (actualizar conteos de vehículos)"""
    REQUEST_COUNT.labels(method="POST", endpoint="/traffic/simulate", status="200").inc()
    
    for intersection_id, data in intersecciones.items():
        # Simular variación en conteo de vehículos
        data["vehicle_count"] = max(50, data["vehicle_count"] + random.randint(-50, 50))
        data["average_speed_kmh"] = max(5.0, min(60.0, data["average_speed_kmh"] + random.uniform(-5, 5)))
        
        # Cambiar fase de semáforo aleatoriamente
        phases = ["NS_GREEN", "NS_RED", "EW_GREEN", "EW_RED"]
        data["signal_phase"] = random.choice(phases)
    
    return {
        "status": "simulated",
        "timestamp": datetime.now().isoformat(),
        "intersections_updated": len(intersecciones)
    }


# Background task para simular sensores
async def simulate_sensors_background():
    """Tarea en segundo plano que simula sensores cada 10 segundos"""
    while True:
        await asyncio.sleep(10)
        for intersection_id, data in intersecciones.items():
            data["vehicle_count"] = max(50, data["vehicle_count"] + random.randint(-30, 30))
            data["average_speed_kmh"] = max(5.0, min(60.0, data["average_speed_kmh"] + random.uniform(-3, 3)))


@app.on_event("startup")
async def startup_event():
    asyncio.create_task(simulate_sensors_background())


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)
