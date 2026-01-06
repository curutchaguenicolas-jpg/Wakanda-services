#!/usr/bin/env python3
"""
Script de pruebas de integración para Wakanda Services
Prueba todos los endpoints principales de la API
"""
import requests
import time
import json
from typing import Dict, Any

# Configuración
GATEWAY_URL = "http://localhost:8080"
COLORS = {
    'GREEN': '\033[92m',
    'RED': '\033[91m',
    'YELLOW': '\033[93m',
    'BLUE': '\033[94m',
    'END': '\033[0m'
}


def print_test(test_name: str, result: bool, details: str = ""):
    """Imprimir resultado de test"""
    status = f"{COLORS['GREEN']}✓ PASS{COLORS['END']}" if result else f"{COLORS['RED']}✗ FAIL{COLORS['END']}"
    print(f"{status} - {test_name}")
    if details:
        print(f"    {details}")


def test_endpoint(method: str, url: str, data: Dict[Any, Any] = None, expected_status: int = 200) -> tuple:
    """Probar un endpoint"""
    try:
        if method == "GET":
            response = requests.get(url, timeout=10)
        elif method == "POST":
            response = requests.post(url, json=data, timeout=10)
        elif method == "PATCH":
            response = requests.patch(url, json=data, timeout=10)
        else:
            return False, "Método no soportado"
        
        success = response.status_code == expected_status
        return success, response.json() if success else f"Status: {response.status_code}"
    except Exception as e:
        return False, str(e)


def run_tests():
    """Ejecutar todas las pruebas"""
    print(f"\n{COLORS['BLUE']}{'='*60}{COLORS['END']}")
    print(f"{COLORS['BLUE']}  WAKANDA SERVICES - PRUEBAS DE INTEGRACIÓN{COLORS['END']}")
    print(f"{COLORS['BLUE']}{'='*60}{COLORS['END']}\n")
    
    # Esperar que los servicios estén listos
    print("⏳ Esperando que los servicios estén disponibles...")
    time.sleep(5)
    
    total_tests = 0
    passed_tests = 0
    
    # Test 1: Gateway Status
    print(f"\n{COLORS['YELLOW']}[1] GATEWAY{COLORS['END']}")
    success, result = test_endpoint("GET", f"{GATEWAY_URL}/")
    print_test("Gateway raíz", success)
    total_tests += 1
    if success: passed_tests += 1
    
    success, result = test_endpoint("GET", f"{GATEWAY_URL}/api/status")
    print_test("Estado de todos los servicios", success)
    total_tests += 1
    if success: passed_tests += 1
    
    # Test 2: Tráfico
    print(f"\n{COLORS['YELLOW']}[2] GESTIÓN DE TRÁFICO{COLORS['END']}")
    success, result = test_endpoint("GET", f"{GATEWAY_URL}/api/traffic/status")
    print_test("Obtener estado de tráfico", success)
    total_tests += 1
    if success: passed_tests += 1
    
    success, result = test_endpoint("GET", f"{GATEWAY_URL}/api/traffic/status/I-12")
    print_test("Obtener intersección específica", success)
    total_tests += 1
    if success: passed_tests += 1
    
    success, result = test_endpoint("POST", f"{GATEWAY_URL}/api/traffic/adjust", {
        "intersection_id": "I-12",
        "new_green_seconds": 60
    })
    print_test("Ajustar semáforo", success)
    total_tests += 1
    if success: passed_tests += 1
    
    # Test 3: Energía
    print(f"\n{COLORS['YELLOW']}[3] GESTIÓN DE ENERGÍA{COLORS['END']}")
    success, result = test_endpoint("GET", f"{GATEWAY_URL}/api/energy/grid")
    print_test("Obtener estado del grid", success)
    total_tests += 1
    if success: passed_tests += 1
    
    success, result = test_endpoint("POST", f"{GATEWAY_URL}/api/energy/report", {
        "meter_id": "TEST-001",
        "consumption_kwh": 25.5,
        "location": "Test Location"
    })
    print_test("Reportar consumo de energía", success)
    total_tests += 1
    if success: passed_tests += 1
    
    success, result = test_endpoint("GET", f"{GATEWAY_URL}/api/energy/meters")
    print_test("Obtener medidores", success)
    total_tests += 1
    if success: passed_tests += 1
    
    # Test 4: Agua
    print(f"\n{COLORS['YELLOW']}[4] GESTIÓN DE AGUA{COLORS['END']}")
    success, result = test_endpoint("GET", f"{GATEWAY_URL}/api/water/pressure")
    print_test("Obtener presión de agua", success)
    total_tests += 1
    if success: passed_tests += 1
    
    success, result = test_endpoint("GET", f"{GATEWAY_URL}/api/water/pressure/Sector-A")
    print_test("Obtener presión de sector específico", success)
    total_tests += 1
    if success: passed_tests += 1
    
    success, result = test_endpoint("POST", f"{GATEWAY_URL}/api/water/leak_alert", {
        "sector": "Sector-A",
        "location": "Calle Test 123",
        "severity": "medium",
        "estimated_loss_lpm": 15.5
    })
    print_test("Reportar fuga de agua", success)
    total_tests += 1
    if success: passed_tests += 1
    
    success, result = test_endpoint("GET", f"{GATEWAY_URL}/api/water/leaks")
    print_test("Obtener fugas", success)
    total_tests += 1
    if success: passed_tests += 1
    
    # Test 5: Residuos
    print(f"\n{COLORS['YELLOW']}[5] GESTIÓN DE RESIDUOS{COLORS['END']}")
    success, result = test_endpoint("GET", f"{GATEWAY_URL}/api/waste/containers")
    print_test("Obtener contenedores", success)
    total_tests += 1
    if success: passed_tests += 1
    
    success, result = test_endpoint("GET", f"{GATEWAY_URL}/api/waste/containers/CNT-001")
    print_test("Obtener contenedor específico", success)
    total_tests += 1
    if success: passed_tests += 1
    
    success, result = test_endpoint("POST", f"{GATEWAY_URL}/api/waste/request_pickup", {
        "container_id": "CNT-001",
        "priority": "normal"
    })
    print_test("Solicitar recolección", success)
    total_tests += 1
    if success: passed_tests += 1
    
    success, result = test_endpoint("GET", f"{GATEWAY_URL}/api/waste/statistics")
    print_test("Obtener estadísticas", success)
    total_tests += 1
    if success: passed_tests += 1
    
    # Test 6: Seguridad
    print(f"\n{COLORS['YELLOW']}[6] SEGURIDAD Y VIGILANCIA{COLORS['END']}")
    success, result = test_endpoint("POST", f"{GATEWAY_URL}/api/security/alert", {
        "zone_id": "ZONE-A",
        "alert_type": "suspicious_activity",
        "severity": "medium",
        "description": "Test alert from integration tests",
        "camera_id": "CAM-01"
    })
    print_test("Crear alerta de seguridad", success)
    total_tests += 1
    if success: passed_tests += 1
    
    success, result = test_endpoint("GET", f"{GATEWAY_URL}/api/security/events")
    print_test("Obtener eventos de seguridad", success)
    total_tests += 1
    if success: passed_tests += 1
    
    success, result = test_endpoint("GET", f"{GATEWAY_URL}/api/security/zones")
    print_test("Obtener zonas monitoreadas", success)
    total_tests += 1
    if success: passed_tests += 1
    
    # Test 7: Dashboard
    print(f"\n{COLORS['YELLOW']}[7] DASHBOARD INTEGRADO{COLORS['END']}")
    success, result = test_endpoint("GET", f"{GATEWAY_URL}/api/dashboard")
    print_test("Obtener datos de dashboard", success)
    total_tests += 1
    if success: passed_tests += 1
    
    # Resultados finales
    print(f"\n{COLORS['BLUE']}{'='*60}{COLORS['END']}")
    print(f"{COLORS['BLUE']}  RESULTADOS{COLORS['END']}")
    print(f"{COLORS['BLUE']}{'='*60}{COLORS['END']}")
    print(f"Total de pruebas: {total_tests}")
    print(f"{COLORS['GREEN']}Exitosas: {passed_tests}{COLORS['END']}")
    print(f"{COLORS['RED']}Fallidas: {total_tests - passed_tests}{COLORS['END']}")
    print(f"Tasa de éxito: {(passed_tests/total_tests)*100:.1f}%\n")
    
    if passed_tests == total_tests:
        print(f"{COLORS['GREEN']}🎉 ¡Todas las pruebas pasaron!{COLORS['END']}\n")
        return 0
    else:
        print(f"{COLORS['RED']}⚠️  Algunas pruebas fallaron{COLORS['END']}\n")
        return 1


if __name__ == "__main__":
    exit(run_tests())
