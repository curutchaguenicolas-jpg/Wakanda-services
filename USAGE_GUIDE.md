# 📘 Guía de Uso - Wakanda Services

## Escenarios de Uso Comunes

### 1. Monitoreo de Tráfico en Tiempo Real

**Escenario:** Consultar el estado actual del tráfico en todas las intersecciones

```bash
# Obtener estado general
curl http://localhost:8080/api/traffic/status | jq

# Respuesta esperada:
{
  "timestamp": "2025-12-23T10:30:00Z",
  "total_intersections": 3,
  "intersections": {
    "I-12": {
      "vehicle_count": 324,
      "average_speed_kmh": 14.2,
      "signal_phase": "NS_GREEN",
      "green_seconds": 45
    },
    ...
  },
  "average_congestion": 308.33
}
```

**Ajustar semáforo basado en congestión:**

```bash
curl -X POST http://localhost:8080/api/traffic/adjust \
  -H "Content-Type: application/json" \
  -d '{
    "intersection_id": "I-12",
    "new_green_seconds": 60
  }' | jq
```

### 2. Gestión del Smart Grid

**Escenario:** Monitorear el estado de la red eléctrica y registrar consumo

```bash
# Consultar estado del grid
curl http://localhost:8080/api/energy/grid | jq

# Reportar consumo de un medidor
curl -X POST http://localhost:8080/api/energy/report \
  -H "Content-Type: application/json" \
  -d '{
    "meter_id": "M-CENTRO-001",
    "consumption_kwh": 45.8,
    "location": "Centro Comercial"
  }' | jq

# Listar todos los medidores
curl http://localhost:8080/api/energy/meters | jq
```

### 3. Sistema de Alertas de Fugas de Agua

**Escenario:** Reportar y monitorear fugas en la red de agua

```bash
# Reportar una fuga detectada
curl -X POST http://localhost:8080/api/water/leak_alert \
  -H "Content-Type: application/json" \
  -d '{
    "sector": "Sector-A",
    "location": "Avenida Principal 789",
    "severity": "high",
    "estimated_loss_lpm": 85.5
  }' | jq

# Consultar todas las fugas activas
curl http://localhost:8080/api/water/leaks | jq

# Ver presión en un sector específico
curl http://localhost:8080/api/water/pressure/Sector-B | jq
```

### 4. Gestión de Residuos y Recolección

**Escenario:** Monitorear contenedores y solicitar recolección

```bash
# Ver estado de todos los contenedores
curl http://localhost:8080/api/waste/containers | jq

# Consultar un contenedor específico
curl http://localhost:8080/api/waste/containers/CNT-001 | jq

# Solicitar recolección urgente
curl -X POST http://localhost:8080/api/waste/request_pickup \
  -H "Content-Type: application/json" \
  -d '{
    "container_id": "CNT-003",
    "priority": "urgent"
  }' | jq

# Ver estadísticas de residuos
curl http://localhost:8080/api/waste/statistics | jq
```

### 5. Sistema de Seguridad y Vigilancia

**Escenario:** Gestionar alertas de seguridad en diferentes zonas

```bash
# Crear alerta de seguridad
curl -X POST http://localhost:8080/api/security/alert \
  -H "Content-Type: application/json" \
  -d '{
    "zone_id": "ZONE-A",
    "alert_type": "intrusion",
    "severity": "high",
    "description": "Intrusión detectada en el perímetro norte",
    "camera_id": "CAM-05"
  }' | jq

# Ver eventos activos
curl "http://localhost:8080/api/security/events?status=active" | jq

# Consultar estado de todas las zonas
curl http://localhost:8080/api/security/zones | jq

# Filtrar eventos por zona
curl "http://localhost:8080/api/security/events?zone_id=ZONE-A" | jq
```

### 6. Dashboard Consolidado

**Escenario:** Obtener vista general de todos los servicios

```bash
# Vista de dashboard con datos de todos los servicios
curl http://localhost:8080/api/dashboard | jq

# Estado de salud de todos los servicios
curl http://localhost:8080/api/status | jq
```

## Flujos de Trabajo Completos

### Flujo 1: Respuesta a Congestión de Tráfico

```bash
# 1. Detectar congestión
TRAFFIC=$(curl -s http://localhost:8080/api/traffic/status/I-12)
VEHICLES=$(echo $TRAFFIC | jq -r '.vehicle_count')

# 2. Si hay congestión, ajustar semáforo
if [ $VEHICLES -gt 350 ]; then
  curl -X POST http://localhost:8080/api/traffic/adjust \
    -H "Content-Type: application/json" \
    -d "{\"intersection_id\":\"I-12\",\"new_green_seconds\":70}"
  echo "Semáforo ajustado debido a congestión"
fi
```

### Flujo 2: Monitoreo de Consumo Energético

```bash
# 1. Obtener estado del grid
GRID=$(curl -s http://localhost:8080/api/energy/grid)
LOAD_PCT=$(echo $GRID | jq -r '.load_percentage')

# 2. Alertar si carga es crítica
if (( $(echo "$LOAD_PCT > 85" | bc -l) )); then
  echo "⚠️ ALERTA: Carga del grid en $LOAD_PCT%"
  # Aquí podrías enviar notificación
fi

# 3. Registrar lecturas de medidores
for i in {1..5}; do
  curl -X POST http://localhost:8080/api/energy/report \
    -H "Content-Type: application/json" \
    -d "{
      \"meter_id\":\"M-AUTO-$i\",
      \"consumption_kwh\":$(shuf -i 10-50 -n 1),
      \"location\":\"Edificio $i\"
    }"
done
```

### Flujo 3: Gestión de Emergencia de Agua

```bash
# 1. Detectar fuga crítica
curl -X POST http://localhost:8080/api/water/leak_alert \
  -H "Content-Type: application/json" \
  -d '{
    "sector": "Sector-C",
    "location": "Hospital Central",
    "severity": "critical",
    "estimated_loss_lpm": 150
  }'

# 2. Consultar presión en el sector afectado
curl http://localhost:8080/api/water/pressure/Sector-C

# 3. Listar todas las fugas activas para priorización
curl http://localhost:8080/api/water/leaks | jq '.leaks[] | select(.status=="pending")'
```

## Pruebas de Resiliencia

### Probar Circuit Breaker

```bash
# 1. Detener un servicio
docker-compose stop gestion-trafico

# 2. Intentar acceder (debería retornar fallback)
curl http://localhost:8080/api/traffic/status | jq

# Respuesta esperada con fallback:
{
  "status": "service_unavailable",
  "service": "gestion-trafico",
  "fallback": true,
  "message": "El servicio gestion-trafico no está disponible temporalmente"
}

# 3. Reiniciar servicio
docker-compose start gestion-trafico

# Esperar 5 segundos y verificar recuperación
sleep 5
curl http://localhost:8080/api/traffic/status | jq
```

### Simular Alta Carga

```bash
# Usando hey (instalar: go install github.com/rakyll/hey@latest)
hey -n 1000 -c 50 -m GET http://localhost:8080/api/traffic/status

# Monitorear métricas en Prometheus
# Ir a http://localhost:9090 y ejecutar:
# rate(http_requests_total[1m])
```

## Consultas Útiles de Prometheus

Accede a http://localhost:9090 y ejecuta estas queries:

```promql
# Tasa de peticiones por segundo (últimos 5 minutos)
rate(http_requests_total[5m])

# Latencia promedio por servicio
rate(http_request_duration_seconds_sum[5m]) / rate(http_request_duration_seconds_count[5m])

# Peticiones totales por endpoint
sum by (endpoint) (http_requests_total)

# Tasa de errores
sum(rate(http_requests_total{status="error"}[5m])) / sum(rate(http_requests_total[5m]))

# Peticiones al segundo por servicio
sum by (job) (rate(http_requests_total[1m]))
```

## Visualización en Jaeger

1. Accede a http://localhost:16686
2. Selecciona servicio: `api-gateway`
3. Click en "Find Traces"
4. Selecciona un trace para ver:
   - Cadena de llamadas entre servicios
   - Duración de cada operación
   - Errores y excepciones

## Tips y Mejores Prácticas

### 1. Monitoreo Continuo
```bash
# Watch en estado de servicios
watch -n 2 'curl -s http://localhost:8080/api/status | jq'

# Logs en tiempo real de todos los servicios
docker-compose logs -f --tail=50
```

### 2. Debugging de un Servicio Específico
```bash
# Ver logs de un servicio
docker-compose logs -f gestion-trafico

# Entrar al contenedor
docker exec -it wakanda-trafico /bin/bash

# Verificar variables de entorno
docker exec wakanda-trafico env | grep SERVICE
```

### 3. Reinicio Rápido de un Servicio
```bash
# Sin reconstruir
docker-compose restart gestion-energia

# Reconstruyendo
docker-compose up -d --build gestion-energia
```

### 4. Limpieza Completa
```bash
# Detener y limpiar todo
docker-compose down -v

# Eliminar imágenes
docker-compose down --rmi all -v
```

## Integración con Otras Herramientas

### Python
```python
import requests

# Obtener dashboard
response = requests.get('http://localhost:8080/api/dashboard')
data = response.json()

# Procesar datos
for service, info in data.items():
    if service != 'timestamp':
        print(f"Servicio: {service}")
        print(f"  Status: {info.get('status', 'N/A')}")
```

### JavaScript/Node.js
```javascript
const axios = require('axios');

async function getTrafficStatus() {
  try {
    const response = await axios.get('http://localhost:8080/api/traffic/status');
    console.log('Traffic Status:', response.data);
  } catch (error) {
    console.error('Error:', error.message);
  }
}

getTrafficStatus();
```

### Postman Collection
Importa esta colección en Postman para probar todos los endpoints:

```json
{
  "info": {
    "name": "Wakanda Services API",
    "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
  },
  "item": [
    {
      "name": "Gateway Status",
      "request": {
        "method": "GET",
        "url": "http://localhost:8080/api/status"
      }
    },
    {
      "name": "Traffic Status",
      "request": {
        "method": "GET",
        "url": "http://localhost:8080/api/traffic/status"
      }
    }
  ]
}
```

## Troubleshooting

### Problema: Servicios no se registran
```bash
# Verificar que service-registry esté funcionando
curl http://localhost:8000/services

# Ver logs del registry
docker-compose logs service-registry

# Reiniciar registry
docker-compose restart service-registry
```

### Problema: Circuit breaker siempre abierto
```bash
# Verificar conectividad entre servicios
docker exec wakanda-gateway ping gestion-trafico

# Verificar logs del gateway
docker-compose logs gateway-api | grep circuit
```

### Problema: Métricas no aparecen en Prometheus
```bash
# Verificar que el servicio exponga métricas
curl http://localhost:8001/metrics

# Verificar configuración de Prometheus
docker exec wakanda-prometheus cat /etc/prometheus/prometheus.yml

# Reiniciar Prometheus
docker-compose restart prometheus
```
