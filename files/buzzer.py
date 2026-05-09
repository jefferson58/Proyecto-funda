# =============================================================
# buzzer.py — StrangerTEC Morse Translator
# Control del buzzer pasivo mediante PWM
# Suena durante toda la presión del botón (retroalimentación)
# =============================================================

from machine import Pin, PWM
from config import BUZZER_PIN, BUZZER_FREQ


class Buzzer:
    """
    Controla el buzzer pasivo con PWM.
    Se activa mientras el jugador mantiene presionado el botón,
    ayudando a distinguir punto (corto) de raya (largo).
    """

    def __init__(self):
        self.pwm = PWM(Pin(BUZZER_PIN))
        self.pwm.freq(BUZZER_FREQ)
        self.apagar()  # Iniciar en silencio

    def encender(self):
        """Activa el buzzer con duty cycle al 50%."""
        self.pwm.duty_u16(32768)  # 50% de 65535

    def apagar(self):
        """Silencia el buzzer (duty cycle 0)."""
        self.pwm.duty_u16(0)

    def beep(self, duracion):
        """
        Emite un beep de duración fija en segundos.
        Útil para retroalimentación de sistema (no del botón).
        """
        import time
        self.encender()
        time.sleep(duracion)
        self.apagar()
