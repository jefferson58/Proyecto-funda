# =============================================================
# panel.py — StrangerTEC Morse Translator
# Lógica del panel de LEDs inspirado en Stranger Things
#
# Distribución del panel:
#   Fila 1 (LED14): A  C  E  G  I  K  M  O  Q  S  U  W  Y
#   Fila 2 (LED15): B  D  F  H  J  L  N  P  R  T  V  X  Z
#   Fila 3 (LED13): 0  1  2  3  4  5  6  7  8  9  -  +
#
# Los 13 LEDs de columna (LED1-LED13) se controlan via
# shift registers. Las filas se activan con los LEDs directos.
# =============================================================

from machine import Pin
import time
from config import LED_FILA1_PIN, LED_FILA2_PIN, LED_FILA3_PIN
from shift_register import ShiftRegister
from buzzer import Buzzer


# ---- Mapeo de caracteres a (fila, columna) ------------------
# fila: 1, 2 o 3
# columna: 1 a 13
MAPA_CARACTERES = {
    # Fila 1 — letras impares del alfabeto
    'A': (1, 1),  'C': (1, 2),  'E': (1, 3),  'G': (1, 4),
    'I': (1, 5),  'K': (1, 6),  'M': (1, 7),  'O': (1, 8),
    'Q': (1, 9),  'S': (1, 10), 'U': (1, 11), 'W': (1, 12),
    'Y': (1, 13),

    # Fila 2 — letras pares del alfabeto
    'B': (2, 1),  'D': (2, 2),  'F': (2, 3),  'H': (2, 4),
    'J': (2, 5),  'L': (2, 6),  'N': (2, 7),  'P': (2, 8),
    'R': (2, 9),  'T': (2, 10), 'V': (2, 11), 'X': (2, 12),
    'Z': (2, 13),

    # Fila 3 — números y símbolos
    '0': (3, 1),  '1': (3, 2),  '2': (3, 3),  '3': (3, 4),
    '4': (3, 5),  '5': (3, 6),  '6': (3, 7),  '7': (3, 8),
    '8': (3, 9),  '9': (3, 10), '-': (3, 11), '+': (3, 12),
}


class Panel:
    """
    Controla el panel completo de LEDs del StrangerTEC.
    Usa los shift registers para las columnas y pines
    directos para las filas.
    """

    def __init__(self):
        self.sr = ShiftRegister()
        self.buzzer = Buzzer()

        # Pines de fila — salida directa del Pico
        self.fila1 = Pin(LED_FILA1_PIN, Pin.OUT)
        self.fila2 = Pin(LED_FILA2_PIN, Pin.OUT)
        self.fila3 = Pin(LED_FILA3_PIN, Pin.OUT)

        self.buzzer = Buzzer()
        # Apagar todo al iniciar
        self.apagar_todo()

    def _activar_fila(self, fila):
        """Activa solo la fila indicada (1, 2 o 3)."""
        self.fila1.value(1 if fila == 1 else 0)
        self.fila2.value(1 if fila == 2 else 0)
        self.fila3.value(1 if fila == 3 else 0)

    def _desactivar_filas(self):
        """Apaga todas las filas."""
        self.fila1.value(0)
        self.fila2.value(0)
        self.fila3.value(0)

    def apagar_todo(self):
        """Apaga el panel completo."""
        self.buzzer.apagar()
        self._desactivar_filas()

    def mostrar_caracter(self, char):
        """
        Enciende el LED correspondiente a un carácter.
        El LED queda encendido hasta que se llame apagar_todo().
        char: carácter a mostrar (mayúscula)
        """
        char = char.upper()
        if char not in MAPA_CARACTERES:
            # Espacio u otro carácter no mapeado: apagar panel
            self.apagar_todo()
            return False

        fila, columna = MAPA_CARACTERES[char]
        self.sr.encender_columna(columna)
        self._activar_fila(fila)
        return True

    def parpadeo_morse(self, char, secuencia_morse, unidad):
        """
        Hace parpadear el LED del carácter siguiendo la
        secuencia Morse (puntos y rayas).

        char: carácter a mostrar
        secuencia_morse: string con '.' y '-', ej: '.-'
        unidad: duración base en segundos (UNIDAD_A o UNIDAD_B)
        """
        if char not in MAPA_CARACTERES:
            return

        fila, columna = MAPA_CARACTERES[char]

        # Preparar columna (se mantiene fija durante el carácter)
        self.sr.encender_columna(columna)

        for i, simbolo in enumerate(secuencia_morse):
            self.buzzer.encender()
            time.sleep_ms(5)  # pequeño delay
            self._activar_fila(fila)
            if simbolo == '.':
                time.sleep(unidad * 1)
            elif simbolo == '-':
                time.sleep(unidad * 3)
            self._desactivar_filas()
            self.buzzer.apagar()
            if i < len(secuencia_morse) - 1:
                time.sleep(unidad * 1)

        # Limpiar al terminar el carácter
        self.buzzer.apagar()
        self._desactivar_filas()

    def test_panel_completo(self):
        """
        Recorre todos los caracteres del panel encendiéndolos
        uno por uno. Para verificar hardware.
        """
        print("=== TEST PANEL: todos los caracteres ===")

        todos = list(MAPA_CARACTERES.keys())
        for char in todos:
            print(f"  Mostrando: {char}")
            self.mostrar_caracter(char)
            time.sleep(0.4)

        self.apagar_todo()
        print("=== TEST PANEL COMPLETADO ===")

    def test_filas(self):
        """Enciende cada fila completa para verificar cableado."""
        print("=== TEST FILAS ===")
        for fila in [1, 2, 3]:
            print(f"  Fila {fila}")
            # Encender todas las columnas disponibles
            for col in range(1, 14):
                self.sr.encender_columna(col)
            self._activar_fila(fila)
            time.sleep(0.8)
            self.apagar_todo()
            time.sleep(0.2)
        print("=== TEST FILAS COMPLETADO ===")