"""
Gestión de Agua - Microservicio para monitoreo de red de agua
Puerto: 8003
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

app = create_service_app("gestion-agua")

# Estado de la red de agua
water_network = {
    "sectors": {
        "Sector-A": {"pressure_psi": 65.2, "flow_rate_lpm": 2340, "quality_index": 98.5},
        "Sector-B": {"pressure_psi": 58.7, "flow_rate_lpm": 1890, "quality_index": 97.2},
        "Sector-C": {"pressure_psi": 72.1, "flow_rate_lpm": 3120, "quality_index": 99.1},
        "Sector-D": {"pressure_psi": 61.5, "flow_rate_lpm": 2560, "quality_index": 98.0}
    },
    "total_consumption_m3": 45678.9
}

# Registro de fugas
leak_alerts: List[dict] = []


class LeakAlert(BaseModel):
    sector: str
    location: str
    severity: str  # low, medium, high, critical
    estimated_loss_lpm: float


@app.get("/")
async def root():
    return {
        "service": "Gestión de Agua",
        "status": "operational",
        "active_leaks": len(leak_alerts)
    }


@app.get("/water/pressure")
async def get_water_pressure():
    """Obtener presión de agua en todos los sectores"""
    REQUEST_COUNT.labels(method="GET", endpoint="/water/pressure", status="200").inc()
    
    # Simular variaciones
    for sector, data in water_network["sectors"].items():
        data["pressure_psi"] = max(40, min(80, data["pressure_psi"] + random.uniform(-3, 3)))
        data["flow_rate_lpm"] = max(1000, data["flow_rate_lpm"] + random.randint(-200, 200))
    
    return {
        "timestamp": datetime.now().isoformat(),
        "sectors": water_network["sectors"],
        "average_pressure": sum(s["pressure_psi"] for s in water_network["sectors"].values()) / len(water_network["sectors"])
    }


@app.get("/water/pressure/{sector}")
async def get_sector_pressure(sector: str):
    """Obtener presión de un sector específico"""
    REQUEST_COUNT.labels(method="GET", endpoint="/water/pressure/:sector", status="200").inc()
    
    if sector not in water_network["sectors"]:
        raise HTTPException(status_code=404, detail=f"Sector {sector} not found")
    
    data = water_network["sectors"][sector]
    
    # Determinar estado
    status = "normal"
    if data["pressure_psi"] < 50:
        status = "low_pressure"
    elif data["pressure_psi"] > 75:
        status = "high_pressure"
    
    return {
        "sector": sector,
        "status": status,
        "timestamp": datetime.now().isoformat(),
        **data
    }


@app.post("/water/leak_alert")
async def report_leak(alert: LeakAlert):
    """Reportar una fuga de agua"""
    REQUEST_COUNT.labels(method="POST", endpoint="/water/leak_alert", status="200").inc()
    
    if alert.sector not in water_network["sectors"]:
        raise HTTPException(status_code=404, detail=f"Sector {alert.sector} not found")
    
    leak_data = {
        "id": f"LEAK-{len(leak_alerts) + 1:04d}",
        "sector": alert.sector,
        "location": alert.location,
        "severity": alert.severity,
        "estimated_loss_lpm": alert.estimated_loss_lpm,
        "reported_at": datetime.now().isoformat(),
        "status": "pending"
    }
    
    leak_alerts.append(leak_data)
    
    return {
        "status": "alert_registered",
        "leak_id": leak_data["id"],
        **leak_data
    }


@app.get("/water/leaks")
async def get_leaks():
    """Obtener todas las fugas reportadas"""
    REQUEST_COUNT.labels(method="GET", endpoint="/water/leaks", status="200").inc()
    
    active_leaks = [l for l in leak_alerts if l["status"] == "pending"]
    
    return {
        "total_leaks": len(leak_alerts),
        "active_leaks": len(active_leaks),
        "total_estimated_loss_lpm": sum(l["estimated_loss_lpm"] for l in active_leaks),
        "leaks": leak_alerts
    }


@app.get("/water/consumption")
async def get_consumption():
    """Obtener consumo total de agua"""
    REQUEST_COUNT.labels(method="GET", endpoint="/water/consumption", status="200").inc()
    
    # Simular incremento de consumo
    water_network["total_consumption_m3"] += random.uniform(10, 50)
    
    return {
        "total_consumption_m3": round(water_network["total_consumption_m3"], 2),
        "timestamp": datetime.now().isoformat(),
        "daily_average_m3": round(water_network["total_consumption_m3"] / 30, 2)
    }


@app.patch("/water/leak/{leak_id}/resolve")
async def resolve_leak(leak_id: str):
    """Marcar una fuga como resuelta"""
    REQUEST_COUNT.labels(method="PATCH", endpoint="/water/leak/:id/resolve", status="200").inc()
    
    leak = next((l for l in leak_alerts if l["id"] == leak_id), None)
    if not leak:
        raise HTTPException(status_code=404, detail=f"Leak {leak_id} not found")
    
    leak["status"] = "resolved"
    leak["resolved_at"] = datetime.now().isoformat()
    
    return {
        "status": "leak_resolved",
        "leak_id": leak_id,
        "resolved_at": leak["resolved_at"]
    }


# Simular fugas aleatorias
async def simulate_leaks_background():
    """Simular detección de fugas cada 30 segundos"""
    sectors = list(water_network["sectors"].keys())
    severities = ["low", "medium", "high"]
    
    while True:
        await asyncio.sleep(30)
        # 20% de probabilidad de detectar una fuga
        if random.random() < 0.2 and len([l for l in leak_alerts if l["status"] == "pending"]) < 5:
            sector = random.choice(sectors)
            severity = random.choice(severities)
            loss = random.uniform(5, 50) if severity == "low" else random.uniform(50, 200)
            
            leak_data = {
                "id": f"LEAK-{len(leak_alerts) + 1:04d}",
                "sector": sector,
                "location": f"{sector} - Calle {random.randint(1, 100)}",
                "severity": severity,
                "estimated_loss_lpm": round(loss, 2),
                "reported_at": datetime.now().isoformat(),
                "status": "pending"
            }
            leak_alerts.append(leak_data)


@app.on_event("startup")
async def startup_event():
    asyncio.create_task(simulate_leaks_background())


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8003)
