# =============================================================
# config.py — StrangerTEC Morse Translator
# Configuración central: GPIOs y constantes del sistema
# =============================================================

# ---- Shift Registers 74LS164 --------------------------------
SR_CLK_PIN  = 26   # Clock compartido entre U1 y U2
SR_DATA_PIN = 27   # Data entrada de U1 (U2 recibe Qh de U1)

# ---- LEDs de fila (directos al Pico) ------------------------
LED_FILA1_PIN = 14  # Fila 1: A, C, E, G, I, K, M, O, Q, S, U, W, Y
LED_FILA2_PIN = 15  # Fila 2: B, D, F, H, J, L, N, P, R, T, V, X, Z
LED_FILA3_PIN = 13  # Fila 3: 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, -, +

# ---- Botón pulsador -----------------------------------------
BUTTON_PIN = 16    # Presión corta = punto, presión larga = raya

# ---- Switch de modo -----------------------------------------
SWITCH_PIN1 = 18   # Switch modo parte 1
SWITCH_PIN2 = 17   # Switch modo parte 2
# Si SWITCH_PIN1=LOW y SWITCH_PIN2=LOW => Modo Local
# Si cualquiera es HIGH                => Modo Versus (WiFi)

# ---- Buzzer pasivo ------------------------------------------
BUZZER_PIN = 5     # PWM durante presión del botón

# ---- Temporización Morse ------------------------------------
# Unidad A = 0.2 segundos, Unidad B = 0.3 segundos
UNIDAD_A = 0.2
UNIDAD_B = 0.3

# Unidad activa por defecto
UNIDAD_ACTIVA = UNIDAD_A

# Multiplicadores estándar del código Morse
MULT_PUNTO      = 1   # Duración de un punto
MULT_RAYA       = 3   # Duración de una raya
MULT_SEP_PULSO  = 1   # Silencio entre pulsos del mismo carácter
MULT_SEP_CHAR   = 3   # Silencio entre caracteres
MULT_SEP_PALABRA= 7   # Silencio entre palabras

# Umbral para distinguir punto de raya (en segundos)
# Si la presión supera este valor se considera raya
UMBRAL_RAYA = UNIDAD_ACTIVA * 2  # 2 unidades como umbral

# Timeout para detectar fin de carácter (sin presión)
TIMEOUT_CHAR    = UNIDAD_ACTIVA * MULT_SEP_CHAR
TIMEOUT_PALABRA = UNIDAD_ACTIVA * MULT_SEP_PALABRA

# ---- Frecuencia del buzzer ----------------------------------
BUZZER_FREQ = 200  # Hz — coincide con el SONALERT 200Hz del esquemático

# ---- Frases del juego ---------------------------------------
# Mínimo requerido por el proyecto; se pueden modificar entre partidas
FRASES = [
    "SOS",
    "SI",
    "NO",
    "HOLA",
    "TEC",
    "MORSE",
    "STRANGER",
    "UPSIDE DOWN",
    "WILL",
    "HOPPER"
]
