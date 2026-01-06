"""
Seguridad y Vigilancia - Microservicio para monitoreo de seguridad
Puerto: 8005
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

app = create_service_app("seguridad-vigilancia")

# Eventos de seguridad
security_events: List[dict] = []

# Zonas monitoreadas
monitored_zones = {
    "ZONE-A": {"name": "Centro Comercial", "cameras": 12, "status": "normal", "alert_level": 0},
    "ZONE-B": {"name": "Estación de Tren", "cameras": 8, "status": "normal", "alert_level": 0},
    "ZONE-C": {"name": "Plaza Principal", "cameras": 15, "status": "normal", "alert_level": 0},
    "ZONE-D": {"name": "Zona Industrial", "cameras": 6, "status": "normal", "alert_level": 0},
}


class SecurityAlert(BaseModel):
    zone_id: str
    alert_type: str  # intrusion, fire, vandalism, suspicious_activity, medical_emergency
    severity: str  # low, medium, high, critical
    description: str
    camera_id: Optional[str] = None


@app.get("/")
async def root():
    return {
        "service": "Seguridad y Vigilancia",
        "status": "operational",
        "monitored_zones": len(monitored_zones),
        "active_alerts": len([e for e in security_events if e["status"] == "active"])
    }


@app.post("/security/alert")
async def create_alert(alert: SecurityAlert):
    """Crear una alerta de seguridad"""
    REQUEST_COUNT.labels(method="POST", endpoint="/security/alert", status="200").inc()
    
    if alert.zone_id not in monitored_zones:
        raise HTTPException(status_code=404, detail=f"Zone {alert.zone_id} not found")
    
    event_data = {
        "id": f"SEC-{len(security_events) + 1:06d}",
        "zone_id": alert.zone_id,
        "zone_name": monitored_zones[alert.zone_id]["name"],
        "alert_type": alert.alert_type,
        "severity": alert.severity,
        "description": alert.description,
        "camera_id": alert.camera_id,
        "status": "active",
        "created_at": datetime.now().isoformat(),
        "resolved_at": None,
        "response_time_seconds": None
    }
    
    security_events.append(event_data)
    
    # Actualizar nivel de alerta de la zona
    severity_levels = {"low": 1, "medium": 2, "high": 3, "critical": 4}
    current_level = monitored_zones[alert.zone_id]["alert_level"]
    new_level = max(current_level, severity_levels[alert.severity])
    monitored_zones[alert.zone_id]["alert_level"] = new_level
    
    if new_level >= 3:
        monitored_zones[alert.zone_id]["status"] = "alert"
    
    return {
        "status": "alert_created",
        "event_id": event_data["id"],
        **event_data
    }


@app.get("/security/events")
async def get_events(status: Optional[str] = None, zone_id: Optional[str] = None):
    """Obtener eventos de seguridad con filtros opcionales"""
    REQUEST_COUNT.labels(method="GET", endpoint="/security/events", status="200").inc()
    
    filtered_events = security_events
    
    if status:
        filtered_events = [e for e in filtered_events if e["status"] == status]
    
    if zone_id:
        filtered_events = [e for e in filtered_events if e["zone_id"] == zone_id]
    
    return {
        "total_events": len(security_events),
        "filtered_events": len(filtered_events),
        "events": filtered_events
    }


@app.get("/security/events/{event_id}")
async def get_event(event_id: str):
    """Obtener un evento específico"""
    REQUEST_COUNT.labels(method="GET", endpoint="/security/events/:id", status="200").inc()
    
    event = next((e for e in security_events if e["id"] == event_id), None)
    if not event:
        raise HTTPException(status_code=404, detail=f"Event {event_id} not found")
    
    return event


@app.patch("/security/event/{event_id}/resolve")
async def resolve_event(event_id: str, resolution_notes: Optional[str] = None):
    """Resolver un evento de seguridad"""
    REQUEST_COUNT.labels(method="PATCH", endpoint="/security/event/:id/resolve", status="200").inc()
    
    event = next((e for e in security_events if e["id"] == event_id), None)
    if not event:
        raise HTTPException(status_code=404, detail=f"Event {event_id} not found")
    
    if event["status"] != "active":
        return {
            "status": "already_resolved",
            "event_id": event_id,
            "resolved_at": event["resolved_at"]
        }
    
    event["status"] = "resolved"
    event["resolved_at"] = datetime.now().isoformat()
    event["resolution_notes"] = resolution_notes
    
    # Calcular tiempo de respuesta
    created = datetime.fromisoformat(event["created_at"])
    resolved = datetime.fromisoformat(event["resolved_at"])
    event["response_time_seconds"] = (resolved - created).total_seconds()
    
    # Actualizar nivel de alerta de la zona
    zone_id = event["zone_id"]
    active_alerts = [e for e in security_events if e["zone_id"] == zone_id and e["status"] == "active"]
    
    if not active_alerts:
        monitored_zones[zone_id]["alert_level"] = 0
        monitored_zones[zone_id]["status"] = "normal"
    else:
        max_severity = max([{"low": 1, "medium": 2, "high": 3, "critical": 4}[e["severity"]] for e in active_alerts])
        monitored_zones[zone_id]["alert_level"] = max_severity
    
    return {
        "status": "event_resolved",
        "event_id": event_id,
        "resolved_at": event["resolved_at"],
        "response_time_seconds": event["response_time_seconds"]
    }


@app.get("/security/zones")
async def get_zones():
    """Obtener estado de todas las zonas monitoreadas"""
    REQUEST_COUNT.labels(method="GET", endpoint="/security/zones", status="200").inc()
    
    zones_with_stats = []
    for zone_id, zone_data in monitored_zones.items():
        zone_events = [e for e in security_events if e["zone_id"] == zone_id]
        active_events = [e for e in zone_events if e["status"] == "active"]
        
        zones_with_stats.append({
            "zone_id": zone_id,
            **zone_data,
            "total_events": len(zone_events),
            "active_events": len(active_events)
        })
    
    return {
        "timestamp": datetime.now().isoformat(),
        "zones": zones_with_stats
    }


@app.get("/security/zones/{zone_id}")
async def get_zone_status(zone_id: str):
    """Obtener estado detallado de una zona"""
    REQUEST_COUNT.labels(method="GET", endpoint="/security/zones/:id", status="200").inc()
    
    if zone_id not in monitored_zones:
        raise HTTPException(status_code=404, detail=f"Zone {zone_id} not found")
    
    zone_events = [e for e in security_events if e["zone_id"] == zone_id]
    active_events = [e for e in zone_events if e["status"] == "active"]
    recent_events = sorted(zone_events, key=lambda x: x["created_at"], reverse=True)[:10]
    
    return {
        "zone_id": zone_id,
        **monitored_zones[zone_id],
        "total_events": len(zone_events),
        "active_events": len(active_events),
        "recent_events": recent_events
    }


@app.get("/security/statistics")
async def get_statistics():
    """Obtener estadísticas de seguridad"""
    REQUEST_COUNT.labels(method="GET", endpoint="/security/statistics", status="200").inc()
    
    active_events = [e for e in security_events if e["status"] == "active"]
    resolved_events = [e for e in security_events if e["status"] == "resolved"]
    
    # Calcular tiempo promedio de respuesta
    avg_response_time = 0
    if resolved_events:
        response_times = [e["response_time_seconds"] for e in resolved_events if e["response_time_seconds"]]
        avg_response_time = sum(response_times) / len(response_times) if response_times else 0
    
    # Eventos por tipo
    by_type = {}
    for event in security_events:
        alert_type = event["alert_type"]
        if alert_type not in by_type:
            by_type[alert_type] = 0
        by_type[alert_type] += 1
    
    # Eventos por severidad
    by_severity = {}
    for event in security_events:
        severity = event["severity"]
        if severity not in by_severity:
            by_severity[severity] = 0
        by_severity[severity] += 1
    
    return {
        "timestamp": datetime.now().isoformat(),
        "total_events": len(security_events),
        "active_events": len(active_events),
        "resolved_events": len(resolved_events),
        "average_response_time_seconds": round(avg_response_time, 2),
        "events_by_type": by_type,
        "events_by_severity": by_severity
    }


# Simular eventos aleatorios
async def simulate_events_background():
    """Simular detección de eventos cada 40 segundos"""
    alert_types = ["intrusion", "suspicious_activity", "vandalism", "fire", "medical_emergency"]
    severities = ["low", "medium", "high"]
    zone_ids = list(monitored_zones.keys())
    
    while True:
        await asyncio.sleep(40)
        # 30% de probabilidad de generar un evento
        if random.random() < 0.3:
            zone_id = random.choice(zone_ids)
            alert_type = random.choice(alert_types)
            severity = random.choice(severities)
            
            event_data = {
                "id": f"SEC-{len(security_events) + 1:06d}",
                "zone_id": zone_id,
                "zone_name": monitored_zones[zone_id]["name"],
                "alert_type": alert_type,
                "severity": severity,
                "description": f"Detección automática: {alert_type}",
                "camera_id": f"CAM-{random.randint(1, monitored_zones[zone_id]['cameras']):02d}",
                "status": "active",
                "created_at": datetime.now().isoformat(),
                "resolved_at": None,
                "response_time_seconds": None
            }
            security_events.append(event_data)


@app.on_event("startup")
async def startup_event():
    asyncio.create_task(simulate_events_background())


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8005)
