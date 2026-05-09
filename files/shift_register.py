# =============================================================
# shift_register.py — StrangerTEC Morse Translator
# Control del par de 74LS164 en daisy-chain
# U1: columnas LED1-LED8  (bits 0-7)
# U2: columnas LED9-LED13 (bits 8-12), bits 13-15 no usados
# Total: 16 bits enviados en serie, MSB primero
# =============================================================

from machine import Pin
import time
from config import SR_CLK_PIN, SR_DATA_PIN


class ShiftRegister:
    """
    Maneja los dos 74LS164 en daisy-chain.
    Los 16 bits representan las 13 columnas del panel.
    Bit 15 = LED1 (primera columna), Bit 3 = LED13 (columna 13).
    Se envía MSB primero porque el 74LS164 desplaza hacia QH.
    """

    def __init__(self):
        # Configurar pines de salida
        self.clk  = Pin(SR_CLK_PIN,  Pin.OUT)
        self.data = Pin(SR_DATA_PIN, Pin.OUT)

        # Estado inicial: todo apagado
        self.clk.value(0)
        self.data.value(0)
        self.limpiar()

    def _pulso_clk(self):
        """Genera un pulso de clock para desplazar un bit."""
        self.clk.value(1)
        time.sleep_us(10)  # Pequeño delay para estabilidad
        self.clk.value(0)
        time.sleep_us(10)

    def enviar_bits(self, valor_16bits):
        """
        Envía 16 bits al par de shift registers.
        El bit más significativo (bit 15) llega primero a U1-QA,
        y después de 8 pulsos pasa al daisy-chain de U2.
        
        valor_16bits: entero de 0 a 65535
                      bit 15 -> columna 1 (LED1)
                      bit 3  -> columna 13 (LED13)
                      bits 2,1,0 -> no usados (U2 QF,QG,QH)
        """
        for i in range(15, -1, -1):  # De bit 15 a bit 0
            bit = (valor_16bits >> i) & 1
            self.data.value(bit)
            self._pulso_clk()

    def encender_columna(self, columna):
        """
        Enciende una sola columna (1-13), apaga las demás.
        columna: 1 a 13
        """
        if columna < 1 or columna > 13:
            self.limpiar()
            return

        # La columna 1 corresponde al bit 15 (MSB)
        # La columna 13 corresponde al bit 3
        bit_pos = 15 - (columna - 1)  # bit 15 para col 1, bit 3 para col 13
        valor = 1 << bit_pos
        self.enviar_bits(valor)

    def limpiar(self):
        """Apaga todas las columnas del panel."""
        self.enviar_bits(0x0000)

    def test_secuencia(self):
        """
        Enciende los LEDs de columna uno por uno en secuencia.
        Útil para verificar el hardware en el protoboard.
        """
        print("=== TEST SHIFT REGISTER: secuencia columnas ===")
        for col in range(1, 14):
            print(f"  Columna {col} (LED{col})")
            self.encender_columna(col)
            time.sleep(0.3)
        self.limpiar()
        print("=== TEST COMPLETADO ===")
