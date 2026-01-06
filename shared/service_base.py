"""
Módulo base compartido para todos los microservicios de Wakanda
Incluye: registro de servicios, métricas Prometheus, trazabilidad OpenTelemetry
"""
import httpx
import logging
from typing import Optional
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import Resource
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from fastapi import FastAPI, Response
from contextlib import asynccontextmanager
import os

# Configuración de logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Métricas Prometheus
REQUEST_COUNT = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status']
)

REQUEST_LATENCY = Histogram(
    'http_request_duration_seconds',
    'HTTP request latency',
    ['method', 'endpoint']
)

SERVICE_CALLS = Counter(
    'service_calls_total',
    'Total calls to other services',
    ['target_service', 'status']
)


class ServiceRegistry:
    """Cliente para registro y descubrimiento de servicios"""
    
    def __init__(self, registry_url: str):
        self.registry_url = registry_url
        
    async def register(self, service_name: str, service_url: str, port: int):
        """Registrar un servicio en el registry"""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.post(
                    f"{self.registry_url}/register",
                    json={
                        "name": service_name,
                        "url": service_url,
                        "port": port,
                        "health_check": f"{service_url}/health"
                    }
                )
                if response.status_code == 200:
                    logger.info(f"✅ Servicio {service_name} registrado correctamente")
                else:
                    logger.error(f"❌ Error al registrar {service_name}: {response.text}")
        except Exception as e:
            logger.error(f"❌ Error conectando al registry: {e}")
    
    async def discover(self, service_name: str) -> Optional[str]:
        """Descubrir la URL de un servicio"""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.registry_url}/discover/{service_name}")
                if response.status_code == 200:
                    data = response.json()
                    return data.get("url")
        except Exception as e:
            logger.error(f"Error discovering service {service_name}: {e}")
        return None


def setup_tracing(service_name: str, jaeger_host: str = "jaeger", jaeger_port: int = 6831):
    """Configurar OpenTelemetry con exportación a Jaeger"""
    
    # Crear recurso con el nombre del servicio
    resource = Resource.create({
        "service.name": service_name,
        "service.instance.id": f"{service_name}-1"
    })
    
    # Configurar el proveedor de trazas
    tracer_provider = TracerProvider(resource=resource)
    
    # Configurar el exportador de Jaeger
    jaeger_exporter = JaegerExporter(
        agent_host_name=jaeger_host,
        agent_port=jaeger_port,
    )
    
    # Agregar el procesador de spans
    tracer_provider.add_span_processor(
        BatchSpanProcessor(jaeger_exporter)
    )
    
    # Establecer el proveedor global
    trace.set_tracer_provider(tracer_provider)
    
    logger.info(f"🔍 Trazabilidad configurada para {service_name} -> Jaeger ({jaeger_host}:{jaeger_port})")


def create_service_app(service_name: str, version: str = "1.0.0") -> FastAPI:
    """Factory para crear una aplicación FastAPI con configuración estándar"""
    
    # Variables de entorno
    registry_url = os.getenv("REGISTRY_URL", "http://service-registry:8000")
    service_port = int(os.getenv("SERVICE_PORT", "8000"))
    service_host = os.getenv("SERVICE_HOST", service_name)
    jaeger_host = os.getenv("JAEGER_HOST", "jaeger")
    
    registry_client = ServiceRegistry(registry_url)
    
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Startup
        logger.info(f"🚀 Iniciando servicio: {service_name}")
        setup_tracing(service_name, jaeger_host)
        
        # Registrar servicio
        service_url = f"http://{service_host}:{service_port}"
        await registry_client.register(service_name, service_url, service_port)
        
        yield
        
        # Shutdown
        logger.info(f"🛑 Deteniendo servicio: {service_name}")
    
    app = FastAPI(
        title=f"Wakanda - {service_name}",
        version=version,
        lifespan=lifespan
    )
    
    # Instrumentar con OpenTelemetry
    FastAPIInstrumentor.instrument_app(app)
    
    # Endpoint de métricas Prometheus
    @app.get("/metrics")
    async def metrics():
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
    
    # Health check
    @app.get("/health")
    async def health():
        REQUEST_COUNT.labels(method="GET", endpoint="/health", status="200").inc()
        return {
            "status": "healthy",
            "service": service_name,
            "version": version
        }
    
    # Almacenar registry_client en el estado de la app
    app.state.registry_client = registry_client
    
    return app


async def call_service_with_retry(
    registry_client: ServiceRegistry,
    service_name: str,
    endpoint: str,
    method: str = "GET",
    json_data: Optional[dict] = None,
    max_retries: int = 3,
    timeout: float = 5.0
) -> Optional[dict]:
    """
    Llamar a otro servicio con reintentos y manejo de errores
    """
    tracer = trace.get_tracer(__name__)
    
    for attempt in range(max_retries):
        try:
            # Descubrir servicio
            service_url = await registry_client.discover(service_name)
            if not service_url:
                logger.warning(f"⚠️ Servicio {service_name} no encontrado (intento {attempt + 1}/{max_retries})")
                SERVICE_CALLS.labels(target_service=service_name, status="not_found").inc()
                continue
            
            url = f"{service_url}{endpoint}"
            
            with tracer.start_as_current_span(f"call_{service_name}") as span:
                span.set_attribute("http.method", method)
                span.set_attribute("http.url", url)
                span.set_attribute("service.name", service_name)
                
                async with httpx.AsyncClient(timeout=timeout) as client:
                    if method == "GET":
                        response = await client.get(url)
                    elif method == "POST":
                        response = await client.post(url, json=json_data)
                    else:
                        response = await client.request(method, url, json=json_data)
                    
                    span.set_attribute("http.status_code", response.status_code)
                    
                    if response.status_code == 200:
                        SERVICE_CALLS.labels(target_service=service_name, status="success").inc()
                        return response.json()
                    else:
                        logger.warning(f"⚠️ Error en {service_name}: {response.status_code}")
                        SERVICE_CALLS.labels(target_service=service_name, status="error").inc()
                        
        except httpx.TimeoutException:
            logger.warning(f"⏱️ Timeout llamando a {service_name} (intento {attempt + 1}/{max_retries})")
            SERVICE_CALLS.labels(target_service=service_name, status="timeout").inc()
        except Exception as e:
            logger.error(f"❌ Error llamando a {service_name}: {e}")
            SERVICE_CALLS.labels(target_service=service_name, status="error").inc()
    
    return None
