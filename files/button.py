# =============================================================
# button.py — StrangerTEC Morse Translator
# Lectura del botón pulsador S1
# Presión corta = punto (.)
# Presión larga  = raya  (-)
# El buzzer suena durante toda la presión
# =============================================================

from machine import Pin
import time
from config import BUTTON_PIN, UMBRAL_RAYA, TIMEOUT_CHAR, TIMEOUT_PALABRA
from buzzer import Buzzer


class Boton:
    """
    Lee el botón pulsador y clasifica cada presión
    como punto o raya según el tiempo de presión.
    También detecta los silencios para saber cuándo
    termina un carácter o una palabra.
    """

    def __init__(self):
        # Pull-down interno según indicación del proyecto
        self.pin = Pin(BUTTON_PIN, Pin.IN, Pin.PULL_DOWN)
        self.buzzer = Buzzer()
        self.UMBRAL_RAYA = UMBRAL_RAYA

    def leer_presion(self):
        """
        Espera y mide una presión del botón.
        Retorna '.' para punto o '-' para raya.
        Bloquea hasta que el botón es presionado y soltado.
        El buzzer suena durante la presión.
        """
        # Esperar a que el botón sea presionado
        while self.pin.value() == 0:
            time.sleep_ms(10)

        # Botón presionado — encender buzzer y medir tiempo
        self.buzzer.encender()
        t_inicio = time.ticks_ms()

        # Esperar a que el botón sea soltado
        while self.pin.value() == 1:
            time.sleep_ms(10)

        # Botón soltado — apagar buzzer
        self.buzzer.apagar()
        duracion = time.ticks_diff(time.ticks_ms(), t_inicio) / 1000.0  # en segundos

        # Clasificar según umbral
        if duracion >= UMBRAL_RAYA:
            return '-'
        else:
            return '.'

    def esperar_silencio(self, timeout):
        """
        Espera hasta que pasen 'timeout' segundos sin presión.
        Retorna True si se cumplió el timeout (sin presión).
        Retorna False si el botón fue presionado antes.
        """
        t_inicio = time.ticks_ms()
        while True:
            if self.pin.value() == 1:
                return False  # Botón presionado antes del timeout
            elapsed = time.ticks_diff(time.ticks_ms(), t_inicio) / 1000.0
            if elapsed >= timeout:
                return True  # Timeout cumplido
            time.sleep_ms(10)

    def leer_caracter_morse(self):
        """
        Lee una secuencia completa de puntos y rayas hasta
        detectar el silencio de fin de carácter (3 unidades).

        Retorna el string de la secuencia Morse, ej: '.-'
        Retorna None si se detecta silencio de palabra (7 unidades)
        o si no se recibe ninguna presión.
        """
        from config import UNIDAD_ACTIVA
        simbolos = []

        # Leer primera presión obligatoria
        simbolo = self.leer_presion()
        simbolos.append(simbolo)

        # Seguir leyendo hasta silencio de fin de carácter
        while True:
            # Esperar silencio entre pulsos (1 unidad)
            # Si no hay presión en 3 unidades, terminó el carácter
            fin_char = self.esperar_silencio(TIMEOUT_CHAR)
            if fin_char:
                break  # Fin del carácter
            else:
                # Hubo otra presión antes del timeout
                simbolo = self.leer_presion()
                simbolos.append(simbolo)

        return ''.join(simbolos) if simbolos else None

    def detectar_fin_palabra(self):
        """
        Espera para detectar si el silencio es de fin de palabra
        (7 unidades). Llamar después de leer un carácter.
        Retorna True si es fin de palabra, False si hay más caracteres.
        """
        return self.esperar_silencio(TIMEOUT_PALABRA)