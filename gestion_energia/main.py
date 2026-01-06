"""
Gestión de Energía - Microservicio para smart grid y medidores inteligentes
Puerto: 8002
"""
import sys
sys.path.append('/app/shared')

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, List, Optional
from datetime import datetime
import random
import asyncio
from service_base import create_service_app, REQUEST_COUNT
import uvicorn

app = create_service_app("gestion-energia")

# Simulación de grid
grid_status = {
    "total_capacity_mw": 500.0,
    "current_load_mw": 342.5,
    "renewable_percentage": 45.2,
    "grid_frequency_hz": 60.0,
    "voltage_kv": 13.8,
    "last_update": datetime.now().isoformat()
}

# Medidores inteligentes
smart_meters: Dict[str, dict] = {}


class EnergyReport(BaseModel):
    meter_id: str
    consumption_kwh: float
    location: str


class GridAlert(BaseModel):
    alert_type: str
    severity: str
    message: str


@app.get("/")
async def root():
    return {
        "service": "Gestión de Energía",
        "status": "operational",
        "smart_meters": len(smart_meters)
    }


@app.get("/energy/grid")
async def get_grid_status():
    """Obtener estado del smart grid"""
    REQUEST_COUNT.labels(method="GET", endpoint="/energy/grid", status="200").inc()
    
    # Actualizar con datos simulados
    grid_status["current_load_mw"] = max(200, min(480, grid_status["current_load_mw"] + random.uniform(-20, 20)))
    grid_status["renewable_percentage"] = max(30, min(70, grid_status["renewable_percentage"] + random.uniform(-5, 5)))
    grid_status["grid_frequency_hz"] = 60.0 + random.uniform(-0.05, 0.05)
    grid_status["last_update"] = datetime.now().isoformat()
    
    load_percentage = (grid_status["current_load_mw"] / grid_status["total_capacity_mw"]) * 100
    
    status = "normal"
    if load_percentage > 90:
        status = "critical"
    elif load_percentage > 75:
        status = "warning"
    
    return {
        "grid_status": status,
        "load_percentage": round(load_percentage, 2),
        **grid_status
    }


@app.post("/energy/report")
async def report_consumption(report: EnergyReport):
    """Recibir reporte de consumo de un medidor inteligente"""
    REQUEST_COUNT.labels(method="POST", endpoint="/energy/report", status="200").inc()
    
    smart_meters[report.meter_id] = {
        "meter_id": report.meter_id,
        "consumption_kwh": report.consumption_kwh,
        "location": report.location,
        "timestamp": datetime.now().isoformat()
    }
    
    return {
        "status": "recorded",
        "meter_id": report.meter_id,
        "consumption_kwh": report.consumption_kwh,
        "timestamp": datetime.now().isoformat()
    }


@app.get("/energy/meters")
async def get_all_meters():
    """Obtener todos los medidores registrados"""
    REQUEST_COUNT.labels(method="GET", endpoint="/energy/meters", status="200").inc()
    
    return {
        "total_meters": len(smart_meters),
        "total_consumption_kwh": sum(m["consumption_kwh"] for m in smart_meters.values()),
        "meters": list(smart_meters.values())
    }


@app.get("/energy/consumption/{meter_id}")
async def get_meter_consumption(meter_id: str):
    """Obtener consumo de un medidor específico"""
    REQUEST_COUNT.labels(method="GET", endpoint="/energy/consumption/:id", status="200").inc()
    
    if meter_id not in smart_meters:
        raise HTTPException(status_code=404, detail=f"Meter {meter_id} not found")
    
    return smart_meters[meter_id]


@app.post("/energy/alert")
async def create_alert(alert: GridAlert):
    """Crear alerta de energía"""
    REQUEST_COUNT.labels(method="POST", endpoint="/energy/alert", status="200").inc()
    
    return {
        "status": "alert_created",
        "alert_type": alert.alert_type,
        "severity": alert.severity,
        "timestamp": datetime.now().isoformat()
    }


# Simular medidores en background
async def simulate_meters_background():
    """Simular lecturas de medidores cada 15 segundos"""
    meter_ids = ["M-001", "M-002", "M-003", "M-004", "M-005"]
    locations = ["Sector A", "Sector B", "Sector C", "Sector D", "Sector E"]
    
    while True:
        await asyncio.sleep(15)
        for meter_id, location in zip(meter_ids, locations):
            consumption = random.uniform(5.0, 50.0)
            smart_meters[meter_id] = {
                "meter_id": meter_id,
                "consumption_kwh": round(consumption, 2),
                "location": location,
                "timestamp": datetime.now().isoformat()
            }


@app.on_event("startup")
async def startup_event():
    asyncio.create_task(simulate_meters_background())


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8002)
