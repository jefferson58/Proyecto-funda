# =============================================================
# main.py — StrangerTEC Morse Translator
# Entry point del sistema MicroPython en la Raspberry Pi Pico W
#
# Modos de operación:
#   - TEST: verifica hardware al arrancar
#   - LOCAL: 2 jugadores, 1 maqueta, comunicación USB serial
#   - VERSUS: 2 maquetas por WiFi (socket TCP)
# =============================================================

import time
import sys
from machine import Pin
from config import SWITCH_PIN1, SWITCH_PIN2, UNIDAD_ACTIVA, FRASES
from panel import Panel
from morse import codificar, decodificar_simbolo, texto_a_morse_str
from button import Boton
from buzzer import Buzzer

import random


# ---- Inicialización de hardware -----------------------------

panel  = Panel()
boton  = Boton()
buzzer = Buzzer()

# Switch de modo con pull-down
switch1 = Pin(SWITCH_PIN1, Pin.IN, Pin.PULL_DOWN)
switch2 = Pin(SWITCH_PIN2, Pin.IN, Pin.PULL_DOWN)


# ---- Utilidades ---------------------------------------------

def leer_modo():
    """
    Lee el switch físico y retorna el modo de juego.
    Retorna 'LOCAL' o 'VERSUS'.
    """
    if switch1.value() == 0 and switch2.value() == 0:
        return 'LOCAL'
    return 'VERSUS'


def seleccionar_frase():
    """Selecciona una frase aleatoria de la lista."""
    return random.choice(FRASES)


def transmitir_frase(frase, unidad=UNIDAD_ACTIVA):
    """
    Muestra una frase completa en el panel de LEDs
    con parpadeo Morse por cada carácter.
    También imprime por serial para debug.
    """
    print(f"[PANEL] Transmitiendo: {frase}")
    print(f"[MORSE] {texto_a_morse_str(frase)}")

    secuencia = codificar(frase)

    for i, (char, codigo) in enumerate(secuencia):
        if char == ' ':
            # Silencio de palabra (7 unidades) — panel apagado
            print(f"[PANEL] Espacio entre palabras")
            panel.apagar_todo()
            time.sleep(unidad * 7)
        else:
            print(f"[PANEL] Carácter: {char} -> {codigo}")
            panel.parpadeo_morse(char, codigo, unidad)

            # Silencio entre caracteres (3 unidades), excepto al final
            if i < len(secuencia) - 1:
                time.sleep(unidad * 3)

    panel.apagar_todo()
    print("[PANEL] Transmisión completa")


def recibir_mensaje():
    """
    Lee el mensaje que el jugador ingresa con el botón en Morse.
    Retorna el string decodificado.
    """
    print("[BOTON] Esperando entrada Morse del jugador...")
    print("[BOTON] Presione el botón para ingresar (corto=punto, largo=raya)")
    print("[BOTON] Silencio de 3u = fin de carácter, 7u = fin de mensaje")

    mensaje = []
    palabra_actual = []

    while True:
        # Leer un carácter completo
        secuencia = boton.leer_caracter_morse()

        if secuencia is None:
            break

        # Decodificar el símbolo Morse
        char = decodificar_simbolo(secuencia)
        print(f"[BOTON] Secuencia: {secuencia} -> {char}")
        palabra_actual.append(char)

        # Verificar si hay fin de palabra o de mensaje
        es_fin_palabra = boton.detectar_fin_palabra()
        if es_fin_palabra:
            if palabra_actual:
                mensaje.append(''.join(palabra_actual))
                palabra_actual = []
            # Doble silencio largo = fin de mensaje completo
            # (el jugador espera más de 14 unidades sin presionar)
            es_fin_mensaje = boton.esperar_silencio(UNIDAD_ACTIVA * 7)
            if es_fin_mensaje:
                break

    # Agregar última palabra si quedó pendiente
    if palabra_actual:
        mensaje.append(''.join(palabra_actual))

    resultado = ' '.join(mensaje)
    print(f"[BOTON] Mensaje recibido: {resultado}")
    return resultado


def calcular_puntaje(original, recibido):
    """
    Compara el mensaje original con el recibido y calcula el puntaje.
    Un punto por cada carácter correcto en la posición correcta.
    """
    original  = original.replace(' ', '').upper()
    recibido  = recibido.replace(' ', '').upper()

    correctos = 0
    total = max(len(original), len(recibido))

    for i in range(min(len(original), len(recibido))):
        if original[i] == recibido[i]:
            correctos += 1

    return correctos, total


# ---- Modo LOCAL ---------------------------------------------

def modo_local():
    """
    Modo local: 2 jugadores, 1 maqueta.
    Jugador A: teclado de la PC (por serial USB).
    Jugador B: botón físico de la maqueta.
    Comunicación por USB serial.
    """
    print("\n========================================")
    print("  STRANGERTEC MORSE TRANSLATOR")
    print("  MODO: LOCAL")
    print("========================================\n")

    puntaje_a = 0
    puntaje_b = 0
    ronda = 1

    while True:
        print(f"\n--- RONDA {ronda} ---")
        frase = seleccionar_frase()
        print(f"[SISTEMA] Frase seleccionada: {frase}")
        print(f"[SERIAL]  Enviando frase a PC...")

        # Enviar frase a la PC por serial
        sys.stdout.write(f"FRASE:{frase}\n")

        time.sleep(1)

        # ---- Turno: Panel transmite, jugador B responde con botón
        print("\n[TURNO B] El panel transmitirá la frase.")
        print("[TURNO B] Jugador B: escuche las luces y responda con el botón.")
        sys.stdout.write("TURNO:B\n")

        time.sleep(2)
        transmitir_frase(frase)

        # Dar tiempo al jugador B para responder
        time.sleep(0.5)
        respuesta_b = recibir_mensaje()
        pts_b, total = calcular_puntaje(frase, respuesta_b)
        puntaje_b += pts_b

        sys.stdout.write(f"RESPUESTA_B:{respuesta_b}\n")
        sys.stdout.write(f"PUNTAJE_B:{puntaje_b}\n")
        print(f"[RESULTADO B] {pts_b}/{total} correctos")

        # ---- Turno: Jugador A responde desde PC (serial)
        print("\n[TURNO A] Jugador A: ingrese su respuesta desde la PC.")
        sys.stdout.write("TURNO:A\n")

        # Esperar respuesta del PC por serial
        respuesta_a = sys.stdin.readline().strip()
        pts_a, total = calcular_puntaje(frase, respuesta_a)
        puntaje_a += pts_a

        sys.stdout.write(f"PUNTAJE_A:{puntaje_a}\n")
        print(f"[RESULTADO A] {pts_a}/{total} correctos")

        # ---- Resultado de la ronda
        ganador = 'A' if puntaje_a > puntaje_b else ('B' if puntaje_b > puntaje_a else 'EMPATE')
        sys.stdout.write(f"RONDA_FIN:{ronda}:A:{puntaje_a}:B:{puntaje_b}:GANADOR:{ganador}\n")
        print(f"\n[RONDA {ronda}] Puntaje A={puntaje_a} | B={puntaje_b} | Ganador: {ganador}")

        ronda += 1
        time.sleep(2)


# ---- Modo VERSUS (WiFi) -------------------------------------

def modo_versus():
    """
    Modo versus: 2 maquetas por WiFi.
    La primera en presionar el botón es Host (servidor socket).
    La segunda es Client.
    """
    import network
    import socket

    print("\n========================================")
    print("  STRANGERTEC MORSE TRANSLATOR")
    print("  MODO: VERSUS (WiFi)")
    print("========================================\n")

    # Credenciales WiFi — modificar según la red del laboratorio
    SSID     = "StrangerTEC_Net"
    PASSWORD = "morse1234"
    PORT     = 5000

    # Conectar a WiFi
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.connect(SSID, PASSWORD)

    print("[WiFi] Conectando...")
    timeout = 10
    while not wlan.isconnected() and timeout > 0:
        time.sleep(1)
        timeout -= 1

    if not wlan.isconnected():
        print("[WiFi] ERROR: No se pudo conectar a la red")
        return

    ip = wlan.ifconfig()[0]
    print(f"[WiFi] Conectado. IP: {ip}")

    # Determinar rol: primero en presionar = Host
    print("[VERSUS] Presione el botón para ser HOST, espere para ser CLIENT")
    print("[VERSUS] Tiene 5 segundos para decidir...")

    es_host = False
    t_inicio = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t_inicio) < 5000:
        if boton.pin.value() == 1:
            es_host = True
            break
        time.sleep_ms(50)

    if es_host:
        _versus_host(ip, PORT)
    else:
        _versus_client(PORT)


def _versus_host(ip, port):
    """Lógica del Host en modo Versus."""
    import socket
    print(f"[HOST] Abriendo servidor en {ip}:{port}")

    srv = socket.socket()
    srv.bind(('', port))
    srv.listen(1)
    print("[HOST] Esperando conexión del Client...")

    conn, addr = srv.accept()
    print(f"[HOST] Client conectado desde {addr}")

    frase = seleccionar_frase()
    conn.send(f"FRASE:{frase}\n".encode())
    print(f"[HOST] Frase enviada al client: {frase}")

    # Transmitir y recibir simultáneamente (simplificado secuencial)
    transmitir_frase(frase)
    respuesta_local = recibir_mensaje()
    conn.send(f"RESPUESTA:{respuesta_local}\n".encode())

    datos = conn.recv(256).decode()
    respuesta_client = datos.replace("RESPUESTA:", "").strip()

    pts_host,   total = calcular_puntaje(frase, respuesta_local)
    pts_client, total = calcular_puntaje(frase, respuesta_client)

    ganador = 'HOST' if pts_host > pts_client else ('CLIENT' if pts_client > pts_host else 'EMPATE')
    print(f"\n[VERSUS] Host={pts_host} | Client={pts_client} | Ganador: {ganador}")

    conn.close()
    srv.close()


def _versus_client(port):
    """Lógica del Client en modo Versus."""
    import socket
    import network

    wlan = network.WLAN(network.STA_IF)
    # Broadcast scan para encontrar al host
    # Simplificado: asume IP del host en .1 de la misma subred
    ip_parts = wlan.ifconfig()[0].split('.')
    host_ip  = f"{ip_parts[0]}.{ip_parts[1]}.{ip_parts[2]}.1"

    print(f"[CLIENT] Conectando al Host en {host_ip}:{port}")

    sock = socket.socket()
    sock.connect((host_ip, port))

    datos = sock.recv(256).decode()
    frase = datos.replace("FRASE:", "").strip()
    print(f"[CLIENT] Frase recibida: {frase}")

    transmitir_frase(frase)
    respuesta = recibir_mensaje()
    sock.send(f"RESPUESTA:{respuesta}\n".encode())

    resultado = sock.recv(256).decode()
    print(f"[CLIENT] Resultado del Host: {resultado}")
    sock.close()


# ---- TEST de hardware ---------------------------------------

def modo_test():
    """
    Secuencia de test para verificar todo el hardware.
    Se ejecuta si se envía 'TEST' por serial al arrancar.
    """
    print("\n========================================")
    print("  STRANGERTEC — MODO TEST DE HARDWARE")
    print("========================================")

    print("\n[1] Test shift register (columnas)...")
    panel.sr.test_secuencia()
    time.sleep(0.5)

    print("\n[2] Test filas (LED14, LED15, LED13)...")
    panel.test_filas()
    time.sleep(0.5)

    print("\n[3] Test panel completo (todos los caracteres)...")
    panel.test_panel_completo()
    time.sleep(0.5)

    print("\n[4] Test buzzer...")
    buzzer.beep(0.3)
    time.sleep(0.2)
    buzzer.beep(0.3)
    time.sleep(0.5)

    print("\n[5] Test transmisión Morse: 'SOS'")
    transmitir_frase("SOS")
    time.sleep(1)

    print("\n[TEST] Todo completado. Iniciando modo normal...")


# ---- Entry point --------------------------------------------

def main():
    print("\n[BOOT] StrangerTEC Morse Translator iniciando...")
    time.sleep(1)

    # Verificar si se solicita modo test por serial
    # (enviar 'TEST\n' en los primeros 2 segundos desde Thonny)
    print("[BOOT] Envíe 'TEST' en 2 segundos para modo test...")
    t = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t) < 2000:
        if sys.stdin in []:  # Non-blocking check simplificado
            break
        time.sleep_ms(100)

    # Leer modo del switch físico
    modo = leer_modo()
    print(f"[BOOT] Modo detectado: {modo}")

    if modo == 'LOCAL':
        modo_local()
    else:
        modo_versus()


# Ejecutar
main()
