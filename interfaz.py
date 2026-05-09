"""
StrangerTEC Morse Translator - Interfaz grafica PC
CE-1104 Fundamentos de Sistemas Computacionales
Instituto Tecnologico de Costa Rica - I Sem. 2026

Esta es la parte de la computadora del proyecto.
Desde aca el Jugador A escribe en codigo Morse usando el teclado,
ve el panel de luces virtual (igual que la maqueta fisica),
y se comunica con la Raspberry Pi Pico W por el cable USB.

Para correrlo necesitas Python 3.12 y estas librerias:
    py -3.12 -m pip install pygame==2.6.1 pyserial
    py -3.12 strangertec_gui.py

Controles durante el juego:
    ESPACIO (presion corta) = punto   (.)
    ESPACIO (presion larga) = raya    (-)
    si no tocas nada un rato = confirma la letra automaticamente
    ENTER                   = mandar la respuesta
    BACKSPACE               = borrar el ultimo caracter
"""

# ============================================================
# 1. LIBRERIAS
#    Antes de hacer cualquier cosa, importamos todo lo que
#    vamos a necesitar en el programa.
# ============================================================

import pygame      # esta es la libreria principal: maneja la ventana, los dibujos,
                   # el teclado, el mouse y el audio

import sys         # solo la usamos para cerrar el programa limpiamente al final

import random      # para elegir la frase al azar y para los efectos de particulas

import time        # para medir cuanto tiempo mantiene presionado el ESPACIO
                   # (eso es lo que diferencia un punto de una raya)

import math        # para calcular senos, que usamos tanto en las animaciones
                   # como para generar los tonos de audio

import struct      # convierte numeros flotantes a bytes binarios
                   # lo necesitamos para fabricar los sonidos desde cero

import threading   # permite que el audio del Morse corra en paralelo con la pantalla
                   # sin esto, la ventana se congela cada vez que suena algo

# pyserial es para hablar con el Pico W por el cable USB
# si no esta instalado el juego igual funciona, solo que sin conexion al hardware
try:
    import serial
    import serial.tools.list_ports   # para ver que puertos COM estan disponibles
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False  # marcamos que no hay serial para no crashear despues


# ============================================================
# 2. CONFIGURACION GENERAL
#    Estos son los valores que controlan el comportamiento
#    del programa. Los ponemos todos juntos arriba para
#    que sea facil cambiarlos sin buscar por todo el codigo.
# ============================================================

SCREEN_W = 1280   # ancho de la ventana en pixeles
SCREEN_H = 800    # alto de la ventana en pixeles
FPS      = 60     # fotogramas por segundo - 60 es lo estandar para que se vea fluido

# Estas son las dos velocidades del codigo Morse que pide el enunciado.
# Todo lo demas se calcula multiplicando estas unidades:
#   punto  = 1 unidad
#   raya   = 3 unidades
#   pausa entre simbolos del mismo caracter = 1 unidad
#   pausa entre letras diferentes           = 3 unidades
#   pausa entre palabras                    = 7 unidades
UNIT_A = 0.2   # Unidad A: 200 milisegundos (mas rapido)
UNIT_B = 0.3   # Unidad B: 300 milisegundos (mas lento, mas facil)


# ============================================================
# 3. TABLA DE CODIGO MORSE
#    Diccionario que convierte cada letra o numero a su
#    secuencia de puntos y rayas.
#    Esta es la convencion exacta del enunciado del proyecto.
# ============================================================

MORSE = {
    # letras del alfabeto
    'A': '.-',    'B': '-...',  'C': '-.-.',  'D': '-..',
    'E': '.',     'F': '..-.',  'G': '--.',   'H': '....',
    'I': '..',    'J': '.---',  'K': '-.-',   'L': '.-..',
    'M': '--',    'N': '-.',    'O': '---',   'P': '.--.',
    'Q': '--.-',  'R': '.-.',   'S': '...',   'T': '-',
    'U': '..-',   'V': '...-',  'W': '.--',   'X': '-..-',
    'Y': '-.--',  'Z': '--..',
    # numeros del 0 al 9
    '1': '.----', '2': '..---', '3': '...--', '4': '....-',
    '5': '.....', '6': '-....', '7': '--...', '8': '---..',
    '9': '----.', '0': '-----',
    # signos especiales que pide el enunciado
    '+': '.-.-.',
    '-': '-....-',
}

# Esta es la tabla al reves: de codigo Morse a letra.
# La usamos cuando el jugador escribe Morse y hay que saber que letra es.
# Ejemplo: si el buffer tiene ".-" buscamos en MORSE_INV y obtenemos 'A'
MORSE_INV = {v: k for k, v in MORSE.items()}


# ============================================================
# 4. FRASES DEL JUEGO
#    El enunciado pide exactamente 15 frases, con maximo
#    16 caracteres cada una, y que se puedan modificar
#    entre partidas. Las minimas requeridas son SOS, SI, NO.
# ============================================================

PHRASES = [
    "SOS",          # 1  - llamada de socorro en Morse, la mas famosa
    "SI",           # 2  - requerida por el enunciado
    "NO",           # 3  - requerida por el enunciado
    "HOLA",         # 4
    "PICO W",       # 5  - el microcontrolador que usamos en el proyecto
    "STRANGER",     # 6  - la serie que inspiro el proyecto
    "UPSIDE DOWN",  # 7  - el "mundo del reves" de Stranger Things
    "WILL",         # 8  - Will Byers, el personaje que usa Morse en la T2
    "ELEVEN",       # 9  - Eleven, la protagonista de la serie
    "MORSE",        # 10 - el nombre del codigo
    "ITCR",         # 11 - nuestro instituto
    "CE 1104",      # 12 - el curso donde hacemos el proyecto
    "JOYCE",        # 13 - Joyce Byers, la mama de Will que pone las luces
    "HAWKINS",      # 14 - la ciudad donde ocurre la serie
    "MIND FLAYER",  # 15 - el villano de la temporada 2 que posee a Will
]


# ============================================================
# 5. DISTRIBUCION DE LEDS EN LA PARED
#    El enunciado dice que la pared de luces tiene 3 filas,
#    igual que en la serie cuando Joyce pone las luces del
#    alfabeto en la pared de su casa.
#    Fila 1: letras impares A C E G I K M O Q S U W Y
#    Fila 2: letras pares  B D F H J L N P R T V X Z
#    Fila 3: numeros y signos
# ============================================================

ROW1 = list("ACEGIKMOQSUWY")   # 13 LEDs en la fila de arriba
ROW2 = list("BDFHJLNPRTVXZ")   # 13 LEDs en la fila del medio
ROW3 = list("0123456789-+")    # 12 LEDs en la fila de abajo


# ============================================================
# 6. COLORES
#    Todos los colores del tema visual, inspirado en
#    Stranger Things: negro, rojos de neon, naranja de leds
#    y verde de terminal de computadora vieja.
#    Formato: (rojo, verde, azul) de 0 a 255.
# ============================================================

C_BG       = (4,   5,   9)   # fondo casi negro con toque azulado oscuro
C_PANEL    = (12,  8,   4)   # fondo de paneles: marron muy oscuro
C_BORDER   = (50,  32,  7)   # bordes: dorado oscuro

C_RED      = (215, 25,  25)  # rojo neon para el titulo STRANGERTEC
C_RED_DIM  = (55,   7,   7)  # rojo apagado para bordes inactivos

C_LED_ON   = (255, 160, 15)  # naranja brillante cuando el LED esta encendido
C_LED_OFF  = (45,  24,   3)  # naranja oscuro cuando el LED esta apagado
C_LED_GL   = (255, 195, 70)  # amarillo para el halo que irradia el LED

C_GREEN    = (0,  225,  85)  # verde neon para la seccion del Jugador A
C_GRN_DIM  = (0,   45,  16)  # verde muy oscuro para fondos de botones verdes

C_GOLD     = (205, 170, 45)  # dorado para titulos de secciones
C_CREAM    = (242, 220,180)  # crema calido para el texto principal
C_GRAY     = (85,  85,  95)  # gris para texto secundario o deshabilitado
C_BLUE     = (75, 155, 255)  # azul para indicar empate en resultados


# ============================================================
# 7. ESTADOS DE LA MAQUINA DE ESTADOS
#    El programa siempre esta en uno de estos tres estados.
#    Cada estado tiene su propia pantalla y su propia logica.
#    Esto se llama "maquina de estados finitos" y es la forma
#    estandar de organizar un juego o aplicacion interactiva.
#
#    CONFIG -> el jugador configura el juego antes de empezar
#    GAME   -> el juego esta activo, el jugador escribe Morse
#    RESULTS -> muestra los resultados al terminar la ronda
# ============================================================

ST_CONFIG  = "config"
ST_GAME    = "game"
ST_RESULTS = "results"


# ============================================================
# 8. INICIALIZACION DE PYGAME
#    pygame.init() arranca todos los modulos internos de pygame.
#    Hay que llamarlo antes de usar cualquier otra funcion.
#    El mixer es el modulo de audio, lo configuramos aqui.
# ============================================================

pygame.init()

# Configuramos el audio con estos parametros:
#   frequency=44100 -> 44100 muestras por segundo (calidad de CD)
#   size=-16        -> cada muestra es un entero de 16 bits con signo
#   channels=1      -> mono, un solo canal (suficiente para Morse)
#   buffer=256      -> buffer pequeno = menos retraso entre tecla y sonido
pygame.mixer.init(frequency=44100, size=-16, channels=1, buffer=256)

# Creamos la ventana con el tamano que definimos arriba
screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))

# Esto es lo que aparece en la barra de titulo de la ventana
pygame.display.set_caption("StrangerTEC Morse Translator  |  CE-1104 ITCR")

# El clock nos ayuda a limitar los fotogramas a 60 por segundo
clock = pygame.time.Clock()


# ============================================================
# 9. FUENTES DE TEXTO
#    Usamos Courier New porque es monoespaciada, parece una
#    terminal vieja o una maquina de escribir, perfecto para
#    el ambiente del proyecto.
# ============================================================

def cargar_fuente(nombre, tamano, negrita=False):
    # intenta cargar la fuente del sistema
    # si no existe (porque la computadora no la tiene instalada)
    # usa la fuente por defecto de pygame para no crashear
    try:
        return pygame.font.SysFont(nombre, tamano, bold=negrita)
    except:
        return pygame.font.Font(None, tamano)

# definimos 8 tamanos de fuente, de mayor a menor
FT  = cargar_fuente("couriernew", 52, negrita=True)  # titulo STRANGERTEC
FB  = cargar_fuente("couriernew", 38, negrita=True)  # texto decodificado grande
FS  = cargar_fuente("couriernew", 26, negrita=True)  # puntajes
FH  = cargar_fuente("couriernew", 18, negrita=True)  # encabezados de seccion
FM  = cargar_fuente("couriernew", 22, negrita=True)  # frase objetivo
FL  = cargar_fuente("couriernew", 13, negrita=True)  # etiqueta debajo de cada LED
Fsm = cargar_fuente("couriernew", 12)                # texto pequeno general
Fti = cargar_fuente("couriernew", 10)                # texto muy pequeno (instrucciones)


# ============================================================
# 10. GENERACION DE SONIDO
#
#     No usamos archivos .mp3 ni .wav. Generamos los tonos
#     matematicamente usando una onda seno.
#
#     La idea es simple: un sonido es una vibracion del aire.
#     Esa vibracion se puede describir con numeros: cuanto se
#     mueve el parlante en cada instante de tiempo.
#
#     Para un tono de 700 Hz (el clasico del Morse) queremos
#     que el parlante vibre 700 veces por segundo.
#     Eso se describe con: sin(2 * pi * 700 * t)
#     donde t es el tiempo en segundos.
#
#     pygame necesita esos numeros en formato de bytes,
#     empaquetados como enteros de 16 bits con struct.pack.
# ============================================================

def generar_tono(frecuencia, duracion_ms, volumen=0.5):
    """
    Genera un tono puro de una sola frecuencia.

    frecuencia  -> Hz del tono. 700 Hz es el estandar Morse.
    duracion_ms -> cuanto dura en milisegundos.
                   un punto a velocidad A = 200ms
                   una raya a velocidad A = 600ms
    volumen     -> de 0.0 (silencio) a 1.0 (maximo)

    Proceso:
      1. Calculamos cuantas muestras necesitamos:
         muestras = 44100 muestras/seg * duracion_en_segundos
         ejemplo: 44100 * 0.2 = 8820 muestras para un punto

      2. Para cada muestra calculamos el valor de la onda:
         valor = sin(2*pi * frecuencia * muestra_actual / 44100)
         esto da un numero entre -1.0 y +1.0

      3. Aplicamos fade de 10ms al inicio y al final.
         Sin esto el sonido empieza y termina de golpe y
         se escucha un "click" o "pop" desagradable.
         El fade hace que entre y salga suavemente.

      4. Multiplicamos por 32767 para convertir de flotante
         (-1.0 a 1.0) a entero de 16 bits (-32768 a 32767).

      5. Empaquetamos con struct.pack('<h', valor) que convierte
         el entero a 2 bytes en formato little-endian,
         que es lo que pygame.mixer entiende.

      6. Juntamos todos los bytes y creamos el Sound.
    """
    SR     = 44100                        # sample rate: muestras por segundo
    n      = int(SR * duracion_ms / 1000) # total de muestras a generar
    fade   = min(int(SR * 0.010), n // 4) # 10ms de fade, o maximo el 25% del total
    buf    = bytearray(n * 2)             # reservamos el espacio: 2 bytes por muestra
    DOS_PI = 2.0 * math.pi

    for i in range(n):
        # paso 2: onda seno pura en este instante de tiempo
        onda = math.sin(DOS_PI * frecuencia * i / SR)

        # paso 3: envelope - controla el volumen en cada momento
        if i < fade:
            env = i / fade          # sube de 0 a 1 durante el fade-in
        elif i > n - fade:
            env = (n - i) / fade    # baja de 1 a 0 durante el fade-out
        else:
            env = 1.0               # volumen pleno en el centro

        # paso 4: escalar al rango de 16 bits con signo
        muestra = int(onda * env * volumen * 32767)
        muestra = max(-32768, min(32767, muestra))  # asegurarnos de no pasarnos

        # paso 5: escribir los 2 bytes en el buffer
        struct.pack_into('<h', buf, i * 2, muestra)

    # paso 6: pygame crea el objeto Sound desde el buffer de bytes
    return pygame.mixer.Sound(buffer=bytes(buf))


# Generamos todos los sonidos UNA SOLA VEZ al arrancar.
# Si los generaramos cada vez que hay que sonar, habria un
# retraso notable entre la tecla y el sonido.

SND_PUNTO_A  = generar_tono(700, int(UNIT_A * 1000), 0.55)  # punto vel A (200ms)
SND_RAYA_A   = generar_tono(700, int(UNIT_A * 3000), 0.55)  # raya  vel A (600ms)
SND_PUNTO_B  = generar_tono(700, int(UNIT_B * 1000), 0.55)  # punto vel B (300ms)
SND_RAYA_B   = generar_tono(700, int(UNIT_B * 3000), 0.55)  # raya  vel B (900ms)
SND_CLICK    = generar_tono(1400, 35,  0.18)  # click corto para botones
SND_OK       = generar_tono(880,  140, 0.30)  # tono de confirmacion (correcto)
SND_ERROR    = generar_tono(200,  230, 0.26)  # tono grave (respuesta vacia)


# ============================================================
# 11. REPRODUCCION MORSE EN HILO SEPARADO
#
#     Esta funcion reproduce una frase completa en Morse:
#     suena el audio de cada simbolo Y enciende el LED
#     correspondiente en la pantalla.
#
#     Por que un hilo separado?
#     Porque la reproduccion tiene muchos time.sleep() para
#     las pausas del Morse. Si la corrieramos en el mismo
#     hilo que el juego, la pantalla se congelaria mientras
#     suena. Con threading corre en paralelo y la pantalla
#     sigue actualizandose a 60fps normalmente.
# ============================================================

def reproducir_frase(frase, unidad, leds_encendidos, evento_stop):
    """
    Reproduce la frase en Morse con audio y LEDs en paralelo.

    frase            -> el texto a reproducir, ej: "SOS"
    unidad           -> la unidad base de tiempo en segundos
    leds_encendidos  -> set() compartido con el hilo principal.
                        cuando agregamos un caracter aqui,
                        el hilo de la UI lo lee y enciende ese LED.
    evento_stop      -> threading.Event() que usamos para detener
                        la reproduccion antes de que termine.
                        cuando alguien llama evento_stop.set(),
                        esta funcion para en la proxima iteracion.
    """
    # seleccionamos los sonidos correctos segun la velocidad configurada
    snd_punto = SND_PUNTO_A if unidad == UNIT_A else SND_PUNTO_B
    snd_raya  = SND_RAYA_A  if unidad == UNIT_A else SND_RAYA_B

    for letra in frase.upper():

        # si alguien pidio parar (por ejemplo el jugador presiono ENTER),
        # salimos del loop inmediatamente
        if evento_stop.is_set():
            break

        # espacio entre palabras
        if letra == ' ':
            leds_encendidos.clear()  # apagar LEDs durante el silencio
            # nota: cuando termina una letra ya esperamos 3 unidades,
            # entonces solo esperamos 4 mas para completar las 7 de una pausa de palabra
            time.sleep(unidad * 4)
            continue

        # obtener el codigo Morse de esta letra
        codigo = MORSE.get(letra, '')
        if not codigo:
            continue  # si la letra no esta en la tabla, la saltamos

        # encender el LED de esta letra en la pantalla
        leds_encendidos.clear()   # apagar el LED anterior
        leds_encendidos.add(letra)  # encender el de esta letra

        # reproducir cada simbolo del codigo (punto o raya)
        for i, simbolo in enumerate(codigo):

            if evento_stop.is_set():
                break

            if simbolo == '.':
                snd_punto.play()
                time.sleep(unidad)       # punto dura 1 unidad
            else:
                snd_raya.play()
                time.sleep(unidad * 3)   # raya dura 3 unidades

            # pausa de 1 unidad entre simbolos del mismo caracter
            # pero NO despues del ultimo simbolo (ahi va la pausa entre letras)
            if i < len(codigo) - 1:
                time.sleep(unidad)

        # apagar el LED y esperar la pausa entre letras (3 unidades)
        leds_encendidos.clear()
        time.sleep(unidad * 3)


# ============================================================
# 12. SISTEMA DE PARTICULAS
#
#     Las particulas son puntitos de luz que flotan en el
#     fondo de la pantalla. Dan la sensacion de estar en el
#     Upside Down de Stranger Things, con "cosas flotando"
#     en el ambiente.
#
#     Hay dos tipos de particulas:
#     - Las de fondo: flotan lentamente de abajo hacia arriba
#     - Las de burst: explotan desde un punto (cuando se
#       enciende un LED o se confirma una letra)
# ============================================================

class Particula:
    """
    Una sola particula luminosa.

    Cada particula tiene: posicion, velocidad, tamano, color y vida.
    La vida va de 1.0 (nueva, visible) a 0.0 (muerta, invisible).
    Cuando la vida llega a 0, la particula se elimina y se crea
    una nueva en su lugar para mantener el efecto constante.
    """

    # __slots__ le dice a Python exactamente que atributos tiene este objeto.
    # Esto ahorra memoria cuando hay muchos objetos del mismo tipo.
    __slots__ = ('x', 'y', 'vx', 'vy', 'size', 'life', 'decay', 'color')

    def __init__(self, x=None, y=None, color=None):
        # posicion: aleatoria en toda la pantalla si no se especifica
        self.x = x if x is not None else random.uniform(0, SCREEN_W)
        self.y = y if y is not None else random.uniform(0, SCREEN_H)

        # velocidad horizontal pequena (oscila levemente)
        self.vx = random.uniform(-0.3, 0.3)

        # velocidad vertical siempre negativa = la particula sube
        self.vy = random.uniform(-0.65, -0.1)

        # tamano del punto en pixeles
        self.size = random.uniform(1.0, 2.6)

        # vida completa al nacer
        self.life = 1.0

        # cuanto pierde de vida por frame (las de burst pierden mas)
        self.decay = random.uniform(0.007, 0.015)

        # color aleatorio del tema del juego
        self.color = color or random.choice([
            C_RED, C_LED_ON, (200, 200, 230), C_GREEN
        ])

    def actualizar(self):
        """Mover la particula un paso y reducir su vida."""
        # el sin() le da una oscilacion horizontal suave
        # que hace que parezca que flota en lugar de moverse en linea recta
        self.x    += self.vx + math.sin(time.time() * 2 + self.y * 0.02) * 0.11
        self.y    += self.vy      # sube (vy es negativo)
        self.life -= self.decay   # envejece

    def dibujar(self, surf):
        """Dibujar la particula con transparencia proporcional a su vida."""
        # cuanto menos vida, mas transparente
        alpha = int(self.life * 185)
        if alpha <= 0:
            return  # completamente transparente, no dibujamos nada

        r, g, b = self.color
        tam = int(self.size * 4) + 2

        # para dibujar con transparencia en pygame necesitamos una surface
        # temporal con SRCALPHA (canal de transparencia activado)
        s = pygame.Surface((tam, tam), pygame.SRCALPHA)
        pygame.draw.circle(
            s, (r, g, b, alpha),
            (int(self.size * 2) + 1, int(self.size * 2) + 1),
            int(self.size)
        )
        surf.blit(s, (int(self.x - self.size * 2), int(self.y - self.size * 2)))

    @property
    def muerta(self):
        """La particula esta muerta si se le acabo la vida o subio demasiado."""
        return self.life <= 0 or self.y < -8


class SistemaParticulas:
    """
    Administra todas las particulas juntas.
    Mantiene siempre la misma cantidad de particulas activas:
    cuando una muere, genera una nueva para reemplazarla.
    """

    def __init__(self, n=65):
        self.pool = [Particula() for _ in range(n)]   # crear n particulas iniciales
        self.max  = n

    def actualizar(self):
        """
        Llamar una vez por frame.
        Elimina las muertas, actualiza las vivas y repone hasta el maximo.
        """
        # filtrar las muertas (list comprehension mas eficiente que un loop con remove)
        self.pool = [p for p in self.pool if not p.muerta]
        for p in self.pool:
            p.actualizar()
        # reponer hasta llegar al maximo (genera nuevas en posicion aleatoria)
        while len(self.pool) < self.max:
            self.pool.append(Particula())

    def dibujar(self, surf):
        """Dibujar todas las particulas activas."""
        for p in self.pool:
            p.dibujar(surf)

    def explotar(self, x, y, n=12, color=None):
        """
        Emite una explosion de n particulas desde el punto (x, y).
        Las usamos cuando:
          - Se enciende un LED durante la reproduccion de la frase
          - El jugador confirma una letra correcta al escribir Morse
        
        A diferencia de las de fondo, estas salen en todas direcciones,
        son mas rapidas y mueren mas rapido para un efecto de chispa breve.
        """
        for _ in range(n):
            p       = Particula(x + random.uniform(-4, 4),
                                y + random.uniform(-4, 4), color)
            p.vx    = random.uniform(-2.0,  2.0)   # salen en horizontal tambien
            p.vy    = random.uniform(-2.5,  0.3)   # algunas van para abajo
            p.decay = random.uniform(0.022, 0.038) # mueren mas rapido
            self.pool.append(p)


# ============================================================
# 13. FUNCIONES DE DIBUJO
#     Estas son herramientas de dibujo que usamos en muchos
#     lugares del codigo. En vez de repetir el mismo dibujo
#     cada vez, lo ponemos en una funcion con nombre claro.
# ============================================================

def texto_centrado(surf, texto, fuente, color, cx, y):
    """Dibuja texto centrado horizontalmente en la coordenada cx."""
    s = fuente.render(texto, True, color)
    surf.blit(s, (cx - s.get_width() // 2, y))


def efecto_brillo(surf, cx, cy, radio, color, alpha=65):
    """
    Dibuja el resplandor difuso que rodea a un LED encendido o un boton activo.

    En vez de un circulo solido dibujamos 3 circulos concentricos
    que se hacen mas grandes y mas transparentes hacia afuera.
    Eso da la ilusion de que la luz se difumina en el area circundante,
    como un LED fisico real que ilumina lo que tiene alrededor.

    Capa 1: radio normal,    alpha pleno     -> el nucleo mas brillante
    Capa 2: radio * 1.7,     alpha * 0.36    -> halo intermedio
    Capa 3: radio * 2.5,     alpha * 0.11    -> difusion exterior muy tenue
    """
    r, g, b = color
    for mult_radio, mult_alpha in ((1.0, 1.00), (1.7, 0.36), (2.5, 0.11)):
        rad = int(radio * mult_radio)
        a   = int(alpha * mult_alpha)
        if a < 2:
            continue  # si es casi invisible no vale la pena dibujarlo
        s = pygame.Surface((rad * 2 + 2, rad * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (r, g, b, a), (rad + 1, rad + 1), rad)
        surf.blit(s, (cx - rad - 1, cy - rad - 1))


def fondo_panel(surf, rect, color_borde=None, alpha=212):
    """
    Dibuja el fondo de un panel: rectangulo semi-transparente con borde redondeado.
    Todos los paneles de la interfaz (LEDs, Morse, puntajes) usan esto.
    
    El alpha en 212 en vez de 255 permite ver tenuemente las particulas
    del fondo detras del panel, dando profundidad visual.
    La linea de brillo en el borde superior simula un reflejo de luz,
    como si el panel tuviera grosor.
    """
    bc = color_borde or C_BORDER

    # fondo semi-transparente
    fondo = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
    fondo.fill((*C_PANEL, alpha))
    surf.blit(fondo, rect.topleft)

    # borde redondeado de 2 pixeles
    pygame.draw.rect(surf, bc, rect, 2, border_radius=10)

    # linea de brillo en la arista superior del panel
    pygame.draw.line(surf, (*bc, 58),
                     (rect.x + 14, rect.y + 1),
                     (rect.right - 14, rect.y + 1))


def boton(surf, rect, texto, fuente, fg, bg, bc, hover=False, brillo=False):
    """
    Dibuja un boton interactivo.

    Cuando hover=True (el mouse esta encima del boton):
      - El borde se hace mas grueso (2px en vez de 1px)
      - Aparece un glow alrededor para indicar que es clickeable

    Cuando brillo=True (boton especial como el de iniciar):
      - Siempre tiene el glow, independientemente del hover
    """
    # fondo del boton
    pygame.draw.rect(surf, bg, rect, border_radius=8)

    # glow exterior
    if hover or brillo:
        efecto_brillo(surf, rect.centerx, rect.centery,
                      max(rect.w, rect.h) // 2, bc, 36)

    # borde: mas grueso cuando el mouse esta encima
    pygame.draw.rect(surf, bc, rect, 2 if hover else 1, border_radius=8)

    # texto centrado dentro del boton
    t = fuente.render(texto, True, fg)
    surf.blit(t, (rect.centerx - t.get_width()  // 2,
                  rect.centery - t.get_height() // 2))


def led_visual(surf, cx, cy, etiqueta, encendido, tamano=15):
    """
    Dibuja un LED circular con su letra o numero debajo.

    Cuando encendido=True:
      - Dibujamos el halo difuso (el LED ilumina lo que lo rodea)
      - Encima el cuerpo del LED en naranja brillante
      - Un puntito blanco en la esquina superior simula el reflejo
        de luz en el plastico del LED fisico real

    Cuando encendido=False:
      - Solo un circulo oscuro con borde tenue
    """
    if encendido:
        efecto_brillo(surf, cx, cy, tamano + 10, C_LED_GL, 118)
        pygame.draw.circle(surf, C_LED_GL, (cx, cy), tamano)      # halo
        pygame.draw.circle(surf, C_LED_ON, (cx, cy), tamano - 2)  # cuerpo naranja
        # reflejo especular: simula luz reflejada en el plastico del LED
        pygame.draw.circle(surf, (255, 245, 190),
                           (cx - 2, cy - 3), max(2, tamano // 4))
        color_letra = C_CREAM
    else:
        pygame.draw.circle(surf, C_LED_OFF,  (cx, cy), tamano)
        pygame.draw.circle(surf, (68, 43, 7), (cx, cy), tamano, 1)  # borde tenue
        color_letra = C_GRAY

    # etiqueta (letra o numero) centrada debajo del LED
    lbl = FL.render(etiqueta, True, color_letra)
    surf.blit(lbl, (cx - lbl.get_width() // 2, cy + tamano + 3))


def efecto_crt(surf):
    """
    Superpone lineas horizontales cada 4 pixeles con muy poca opacidad.
    Simula la pantalla rayada de un televisor CRT de los anos 80,
    que es la epoca en que ocurre Stranger Things.
    La opacidad es 20/255 (casi nada) para que sea sutil.
    """
    s = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
    for y in range(0, SCREEN_H, 4):
        pygame.draw.line(s, (0, 0, 0, 20), (0, y), (SCREEN_W, y))
    surf.blit(s, (0, 0))


def ruido_estatico(surf, n=4):
    """
    Pone n pixeles aleatorios grises en la pantalla.
    Simula la 'nieve' o interferencia de un televisor viejo.
    Con solo 4 pixeles es muy sutil pero suma al ambiente.
    """
    for _ in range(n):
        x = random.randint(0, SCREEN_W - 1)
        y = random.randint(0, SCREEN_H - 1)
        v = random.randint(25, 65)   # gris aleatorio
        surf.set_at((x, y), (v, v, v))


def marcas_esquina(surf):
    """
    Dibuja lineas angulares en las cuatro esquinas de la pantalla.
    Es solo decoracion, da sensacion de un visor o sistema tecnico.
    """
    color  = (42, 28, 7)   # dorado muy oscuro
    largo  = 18            # largo de cada trazo

    for esquina_x in (10, SCREEN_W - 10):
        for esquina_y in (10, SCREEN_H - 10):
            # calcular extremo horizontal segun en que esquina estamos
            fin_x = esquina_x + largo if esquina_x < SCREEN_W // 2 else esquina_x - largo
            # calcular extremo vertical
            fin_y = esquina_y + largo if esquina_y < SCREEN_H // 2 else esquina_y - largo

            pygame.draw.line(surf, color, (esquina_x, esquina_y), (fin_x, esquina_y), 1)
            pygame.draw.line(surf, color, (esquina_x, esquina_y), (esquina_x, fin_y), 1)


# ============================================================
# 14. CLASE GAME - el nucleo del programa
#
#     Esta clase tiene absolutamente todo:
#       - La maquina de estados (que pantalla mostrar)
#       - La logica de entrada Morse por teclado
#       - La reproduccion de la frase con audio y LEDs
#       - El calculo de puntaje
#       - La comunicacion serial con el Pico W
#       - El dibujo de las 3 pantallas
#       - El manejo de teclado y mouse
#
#     Flujo de una ronda:
#       start() -> _nueva_ronda() -> submit() -> pantalla_resultados()
#           ^                                          |
#           |__________________________________________|
#                         (nueva ronda)
# ============================================================

class Game:

    def __init__(self):
        """
        Constructor: se llama una sola vez al arrancar el programa.
        Aqui inicializamos todos los atributos que el juego va a usar.
        """

        # en que pantalla estamos ahora mismo
        self.estado = ST_CONFIG

        # ── configuracion elegida por el jugador ───────────────────
        self.unidad      = UNIT_A  # unidad de tiempo Morse activa
        self.sel_unidad  = 0       # indice del boton seleccionado: 0=A, 1=B
        self.sel_modo    = 0       # 0=Local (USB), 1=Versus (WiFi)
        self.sel_juego   = 0       # 0=Escucha y Transmision, 1=Transmision Simple

        # ── las 15 frases del juego (editables desde la pantalla CONFIG) ──
        self.frases         = list(PHRASES)
        self.editando_frase = -1   # cual frase se esta editando (-1 = ninguna)
        self.buf_edicion    = ""   # lo que el jugador va escribiendo al editar

        # ── puntajes y rondas ──────────────────────────────────────
        self.puntaje_a = 0   # puntaje acumulado del Jugador A (teclado)
        self.puntaje_b = 0   # puntaje acumulado del Jugador B (maqueta/Pico)
        self.num_ronda = 1   # numero de ronda actual
        self.resultados= []  # lista de diccionarios con los resultados de cada ronda

        # ── la frase de esta ronda ─────────────────────────────────
        self.frase = ""

        # ── entrada Morse del Jugador A ───────────────────────────
        self.buf_morse    = ""     # simbolos del caracter que esta construyendo
                                   # ejemplo: si presiono corto-largo, buf_morse=".-" (A)
        self.texto_dec    = ""     # texto ya decodificado y confirmado (lo que lleva escrito)
        self.tecla_abajo  = False  # True mientras el ESPACIO esta presionado
        self.t_inicio_esp = 0.0    # cuando empezo a presionar el ESPACIO (para medir duracion)
        self.t_ultimo_up  = 0.0    # cuando solto el ESPACIO por ultima vez (para medir pausas)

        # umbrales de tiempo para la decodificacion automatica
        self.UMBRAL_PUNTO = 0.28   # presion menor a esto = punto, mayor o igual = raya
        self.ESPERA_LETRA = 0.75   # sin tocar 0.75s -> confirmar la letra actual
        self.ESPERA_PALAB = 1.60   # sin tocar 1.60s -> confirmar letra + agregar espacio

        # ── panel de LEDs virtual en pantalla ─────────────────────
        self.leds_encendidos = set()   # que letras tienen su LED encendido ahora
        self.posicion_led    = {}      # cache: {letra: (cx, cy)} para saber donde esta cada LED
        self._leds_anteriores= set()   # los LEDs del frame anterior (para detectar cambios)

        # ── reproduccion Morse en hilo ─────────────────────────────
        self.reproduciendo = False              # True mientras suena la frase
        self._evento_stop  = threading.Event()  # para detener la reproduccion

        # ── sistema de particulas ──────────────────────────────────
        self.particulas = SistemaParticulas(n=65)

        # ── variables de animacion ─────────────────────────────────
        self.t_anim       = 0.0   # tiempo acumulado en segundos para animaciones con sin()
        self.cursor_visible = True  # el cursor "|" parpadea cada 500ms
        self.t_cursor     = 0      # acumulador de ms para el parpadeo del cursor
        self.flicker      = 1.0   # brillo del titulo neon (1.0=lleno, menos=parpadea)

        # LED de feedback: cuando el jugador confirma una letra,
        # ese LED se enciende brevemente en verde
        self._led_feedback      = ''    # cual letra confirmamos
        self._t_led_feedback    = 0.0   # cuando la confirmamos (para apagarla 0.3s despues)

        # flash de pantalla al mandar la respuesta
        self._flash_color  = None   # verde = correcto, rojo = sin puntos
        self._flash_frames = 0      # cuantos frames mas dura el flash (cuenta regresiva)

        # ── comunicacion serial con el Pico W ──────────────────────
        self.conexion_serial = None     # objeto serial.Serial, None si no conectado
        self.puerto_serial   = ""       # el puerto seleccionado, ej: "COM3"
        self.msg_serial      = ""       # mensaje de estado para mostrar en pantalla
        self.color_msg_serial= C_GRAY
        self.puertos_disp    = []       # lista de puertos disponibles en el sistema
        self._escanear_puertos()

        # ── deteccion de clicks del mouse ──────────────────────────
        # Este diccionario guarda los rectangulos de los botones visibles.
        # Se llena en cada _dibujar_*() y se consulta en _manejar_click().
        self._botones = {}
        self.pos_mouse = (0, 0)


    # ============================================================
    # SERIAL - comunicacion con el Pico W
    # ============================================================

    def _escanear_puertos(self):
        if HAS_SERIAL:
            todos = [p.device for p in serial.tools.list_ports.comports()]
            self.puertos_disp = [p for p in todos if 'ACM' in p or 'USB' in p]
            if not self.puertos_disp:
                self.puertos_disp = todos
            if self.puertos_disp:
                self.puerto_serial = self.puertos_disp[0]

    def conectar_serial(self):
        """
        Abre el puerto serial con el Pico W a 115200 baudios.
        El Pico con MicroPython usa esa velocidad por defecto.
        Si falla (puerto ocupado, desconectado, etc.) muestra el error.
        """
        if not HAS_SERIAL:
            self.msg_serial      = "instala pyserial primero"
            self.color_msg_serial = C_RED
            return
        try:
            if self.conexion_serial and self.conexion_serial.is_open:
                self.conexion_serial.close()
            self.conexion_serial  = serial.Serial(self.puerto_serial, 115200, timeout=1)
            self.msg_serial       = f"conectado a {self.puerto_serial}"
            self.color_msg_serial = C_GREEN
            SND_CLICK.play()
        except Exception as e:
            self.msg_serial       = f"error: {e}"
            self.color_msg_serial = C_RED
            SND_ERROR.play()

    def enviar_serial(self, msg):
        """
        Manda un mensaje de texto al Pico W por el cable USB.
        Agregamos '\n' al final para que MicroPython sepa donde termina el mensaje.
        Ejemplos: "PHRASE:SOS" le dice al Pico cual es la frase,
                  "SCORE:30" le manda el puntaje del Jugador A.
        """
        try:
            if self.conexion_serial and self.conexion_serial.is_open:
                self.conexion_serial.write((msg + '\n').encode())
        except:
            pass  # si falla el envio el juego sigue igual

    def leer_serial(self):
        """
        Lee lo que manda el Pico W sin bloquear.
        El Pico manda cosas como "SCORE:20" con el puntaje del Jugador B.
        Retorna la linea leida o None si no habia nada.
        """
        try:
            if self.conexion_serial and self.conexion_serial.is_open:
                if self.conexion_serial.in_waiting:
                    return self.conexion_serial.readline().decode().strip()
        except:
            pass
        return None


    # ============================================================
    # LOGICA DEL JUEGO - rondas y reproduccion
    # ============================================================

    def iniciar_juego(self):
        """
        Transiciona de CONFIG a GAME.
        Aplica la configuracion elegida, resetea los puntajes
        y lanza la primera ronda.
        """
        self.unidad    = UNIT_A if self.sel_unidad == 0 else UNIT_B
        self.puntaje_a = 0
        self.puntaje_b = 0
        self.num_ronda = 1
        self.resultados= []
        SND_CLICK.play()
        self._nueva_ronda()

    def _nueva_ronda(self):
        """
        Prepara y arranca una nueva ronda:
          1. Elige una frase al azar de la lista de 15
          2. Limpia lo que habia escrito el jugador antes
          3. Manda la frase al Pico W por serial
          4. Arranca la reproduccion Morse en un hilo separado

        Por que un hilo separado?
        La funcion reproducir_frase() tiene muchos time.sleep() para
        las pausas del Morse. Si la corrieramos directo en el loop
        principal, la pantalla se congelaria durante esas pausas y
        el juego dejaria de responder al teclado y al mouse.
        Con threading.Thread() la reproduccion corre en paralelo
        y el juego sigue funcionando normalmente.
        """
        self.frase      = random.choice(self.frases)
        self.texto_dec  = ""
        self.buf_morse  = ""
        self.leds_encendidos = set()
        self.estado     = ST_GAME
        self._botones   = {}

        self.enviar_serial(f"PHRASE:{self.frase}")  # avisarle al Pico cual es la frase

        self._evento_stop.clear()  # asegurarnos de que el stop esta desactivado
        self.reproduciendo = True
        # daemon=True: si se cierra el programa, este hilo muere automaticamente
        threading.Thread(target=self._hilo_reproduccion, daemon=True).start()

    def _hilo_reproduccion(self):
        """
        Esta funcion corre dentro del hilo separado.
        Llama a reproducir_frase() y cuando termina marca reproduciendo=False.
        """
        reproducir_frase(
            self.frase,
            self.unidad,
            self.leds_encendidos,   # set compartido con el hilo de la UI
            self._evento_stop       # para poder detenerla desde afuera
        )
        self.reproduciendo = False

    def reproducir_de_nuevo(self):
        """Detiene la reproduccion actual y la empieza desde el principio."""
        self._evento_stop.set()   # detener el hilo actual
        time.sleep(0.05)          # dar tiempo para que el hilo reaccione
        SND_CLICK.play()
        self._evento_stop.clear()
        self.reproduciendo = True
        threading.Thread(target=self._hilo_reproduccion, daemon=True).start()


    # ============================================================
    # LOGICA MORSE - entrada del Jugador A por teclado
    # ============================================================

    def espacio_presionado(self):
        """
        El jugador apreta ESPACIO.
        Guardamos el momento exacto para medir cuanto lo mantiene apretado.
        Reproducimos el tono en loop para que el jugador lo escuche mientras
        presiona y pueda juzgar cuando ya es suficientemente largo para una raya.
        play(-1) significa: repetir el sonido indefinidamente hasta que lo detengamos.
        """
        if not self.tecla_abajo:
            self.tecla_abajo  = True
            self.t_inicio_esp = time.time()
            snd = SND_PUNTO_A if self.unidad == UNIT_A else SND_PUNTO_B
            snd.play(-1)   # loop hasta pygame.mixer.stop()

    def espacio_soltado(self):
        """
        El jugador suelta ESPACIO.
        Medimos cuanto tiempo lo tuvo apretado y decidimos:
          - menos de 0.28s = punto  (.)
          - 0.28s o mas   = raya   (-)
        Paramos el tono del loop y reproducimos el simbolo correcto.
        Guardamos el simbolo en buf_morse y registramos cuando solto
        para poder medir la proxima pausa.
        """
        if not self.tecla_abajo:
            return   # si no estaba presionado, ignorar

        pygame.mixer.stop()   # parar el loop del tono de feedback

        duracion = time.time() - self.t_inicio_esp
        simbolo  = '.' if duracion < self.UMBRAL_PUNTO else '-'

        # reproducir el sonido del simbolo que determino la duracion
        if simbolo == '.':
            snd = SND_PUNTO_A if self.unidad == UNIT_A else SND_PUNTO_B
        else:
            snd = SND_RAYA_A if self.unidad == UNIT_A else SND_RAYA_B
        snd.play()

        self.buf_morse    += simbolo   # agregar al caracter en construccion
        self.tecla_abajo   = False
        self.t_ultimo_up   = time.time()   # registrar cuando solto para medir pausas

    def _revisar_pausas(self):
        """
        Revisa si el jugador lleva suficiente tiempo sin presionar ESPACIO.
        Si es asi, confirma automaticamente la letra o agrega un espacio.
        Se llama cada frame desde actualizar().

        Por que hacerlo por pausas y no por una tecla especial?
        Porque asi funciona el Morse real: la duracion del silencio
        es la que separa los simbolos, las letras y las palabras.
        """
        if self.tecla_abajo or not self.buf_morse:
            return   # si esta presionando o no hay nada en el buffer, no hacemos nada

        tiempo_sin_tocar = time.time() - self.t_ultimo_up

        if tiempo_sin_tocar >= self.ESPERA_PALAB:
            # pausa larga: confirmar la letra Y agregar un espacio de palabra
            self._confirmar_letra()
            if not self.texto_dec.endswith(' '):
                self.texto_dec += ' '
            self.t_ultimo_up = time.time()   # reset para no volver a disparar

        elif tiempo_sin_tocar >= self.ESPERA_LETRA:
            # pausa media: solo confirmar la letra actual
            self._confirmar_letra()

    def _confirmar_letra(self):
        """
        Decodifica el buf_morse actual y lo agrega al texto del jugador.
        Busca el codigo en MORSE_INV:
          - Si lo encuentra: agrega la letra (ej: '.-' -> 'A')
          - Si no lo encuentra: agrega '?' para indicar un error

        Tambien enciende brevemente el LED de la letra confirmada
        y dispara particulas verdes desde ese LED como feedback visual.
        """
        if not self.buf_morse:
            return

        letra           = MORSE_INV.get(self.buf_morse, '?')
        self.texto_dec += letra   # agregar la letra al texto decodificado
        self.buf_morse  = ""      # limpiar el buffer para la proxima letra

        # feedback visual: encender el LED de esta letra y tirar particulas
        if letra not in ('?', ' '):
            self.leds_encendidos = {letra}
            self._led_feedback   = letra
            self._t_led_feedback = time.time()   # para apagarlo 0.3s despues

            if letra in self.posicion_led:
                cx, cy = self.posicion_led[letra]
                self.particulas.explotar(cx, cy, n=11, color=C_GREEN)

    def enviar_respuesta(self):
        """
        El Jugador A presiona ENTER para mandar su respuesta.
        Confirma cualquier letra pendiente en el buffer,
        calcula el puntaje, guarda el resultado y va a resultados.
        """
        if self.buf_morse:
            self._confirmar_letra()   # confirmar lo que quedo pendiente

        puntos = self._calcular_puntaje(self.texto_dec.strip(), self.frase)
        self.puntaje_a += puntos

        self.resultados.append({
            "ronda"  : self.num_ronda,
            "frase"  : self.frase,
            "escrito": self.texto_dec.strip(),
            "puntos" : puntos,
        })

        self.enviar_serial(f"SCORE:{puntos}")   # mandar el puntaje al Pico W

        # flash de pantalla: verde si tuvo puntos, rojo si no escribio nada correcto
        if puntos > 0:
            SND_OK.play()
            self._flash_color  = C_GREEN
            self._flash_frames = 10   # 10 frames a 60fps = ~167ms de flash
        else:
            SND_ERROR.play()
            self._flash_color  = C_RED
            self._flash_frames = 10

        self._evento_stop.set()   # detener la reproduccion si todavia estaba sonando
        self.estado = ST_RESULTS

    def _calcular_puntaje(self, intento, original):
        """
        Compara el intento del jugador con la frase original.
        Da 10 puntos por cada letra que este en la posicion correcta.
        Los espacios se ignoran para comparar solo letras y numeros.

        Ejemplo:
          original = "SOS"  -> "SOS"
          intento  = "SOS"  -> 3 letras correctas = 30 puntos
          intento  = "SO?"  -> 2 letras correctas = 20 puntos
          intento  = ""     -> 0 letras correctas =  0 puntos
        """
        o = original.replace(' ', '').upper()
        a = intento.replace(' ', '').upper()
        return sum(10 for i, c in enumerate(o) if i < len(a) and a[i] == c)

    def _correctas_hasta_ahora(self):
        """
        Cuenta cuantas letras lleva correctas el jugador hasta el momento.
        Alimenta la barra de progreso en tiempo real mientras escribe.
        """
        o = self.frase.replace(' ', '').upper()
        a = self.texto_dec.replace(' ', '').upper()
        return sum(1 for i, c in enumerate(o) if i < len(a) and a[i] == c)


    # ============================================================
    # ACTUALIZAR - logica de cada frame (60 veces por segundo)
    # ============================================================

    def actualizar(self, dt):
        """
        Actualiza todo lo que no es dibujo. Se llama 60 veces por segundo.
        dt = milisegundos desde el frame anterior (viene del clock).

        Hace varias cosas:
          - Acumula el tiempo para animaciones con sin()
          - Actualiza las particulas
          - Revisa si hay que confirmar una letra por pausa automatica
          - Hace parpadear el cursor del texto decodificado
          - Apaga el LED de feedback 0.3s despues de encenderlo
          - Detecta LEDs recien encendidos para tirar particulas
          - Lee mensajes del Pico W por serial
          - Gestiona el flash de pantalla
          - Simula el parpadeo del letrero de neon
        """
        self.t_anim   += dt / 1000.0   # convertir ms a segundos para el sin()
        self.pos_mouse  = pygame.mouse.get_pos()
        self.particulas.actualizar()

        if self.estado == ST_GAME:

            self._revisar_pausas()   # ver si hay que confirmar letra automaticamente

            # parpadeo del cursor: cambiar estado cada 500ms
            self.t_cursor += dt
            if self.t_cursor >= 500:
                self.cursor_visible = not self.cursor_visible
                self.t_cursor = 0

            # apagar el LED de feedback 0.3 segundos despues de encenderlo
            # no lo apagamos si la reproduccion esta activa para no interferir
            if self._t_led_feedback and not self.reproduciendo:
                if time.time() - self._t_led_feedback > 0.3:
                    self.leds_encendidos.discard(self._led_feedback)
                    self._t_led_feedback = 0.0

            # detectar LEDs que se encendieron en ESTE frame (que no estaban antes)
            # y tirar particulas en ellos
            recien_encendidos = self.leds_encendidos - self._leds_anteriores
            for letra in recien_encendidos:
                if letra in self.posicion_led:
                    cx, cy = self.posicion_led[letra]
                    self.particulas.explotar(cx, cy, n=8, color=C_LED_ON)
            self._leds_anteriores = set(self.leds_encendidos)

            # leer mensajes del Pico W (puntaje del Jugador B, etc.)
            msg = self.leer_serial()
            if msg:
                if msg.startswith("SCORE:"):
                    self.puntaje_b = int(msg[6:])

        # contar hacia atras el flash de pantalla
        if self._flash_frames > 0:
            self._flash_frames -= 1

        # efecto de parpadeo del letrero neon:
        # con probabilidad del 0.3% por frame el letrero "falla" un instante
        if random.random() < 0.003:
            self.flicker = random.uniform(0.15, 0.65)   # baja el brillo de golpe
        else:
            self.flicker = min(1.0, self.flicker + 0.055)   # recupera gradualmente


    # ============================================================
    # DIBUJAR - renderizado de cada frame
    # ============================================================

    def dibujar(self):
        """
        Dibuja el frame completo. Se llama 60 veces por segundo.

        El orden de capas importa: lo que dibujamos primero queda "atras".
        Orden de abajo hacia arriba:
          1. Fondo negro solido
          2. Gradiente radial pulsante en el centro (el "portal")
          3. Particulas flotantes
          4. Contenido de la pantalla actual (CONFIG / GAME / RESULTS)
          5. Flash de color al mandar respuesta
          6. Scanlines (efecto tv vieja)
          7. Pixeles de ruido estatico
          8. Marcas decorativas en las esquinas
        """
        screen.fill(C_BG)           # capa 1: limpiar con fondo negro
        self._gradiente_fondo()     # capa 2: gradiente del portal
        self.particulas.dibujar(screen)  # capa 3: particulas

        # capa 4: contenido segun en que pantalla estamos
        if   self.estado == ST_CONFIG:  self._dibujar_config()
        elif self.estado == ST_GAME:    self._dibujar_juego()
        elif self.estado == ST_RESULTS: self._dibujar_resultados()

        # capa 5: flash de pantalla al mandar respuesta
        if self._flash_frames > 0:
            alpha = int(62 * self._flash_frames / 10)  # alpha decrece linealmente
            flash_surf = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            flash_surf.fill((*self._flash_color, alpha))
            screen.blit(flash_surf, (0, 0))

        # capas 6, 7, 8: efectos post-proceso
        efecto_crt(screen)
        ruido_estatico(screen, 4)
        marcas_esquina(screen)

        pygame.display.flip()   # mostrar el frame terminado en la ventana

    def _gradiente_fondo(self):
        """
        Gradiente radial pulsante en el centro de la pantalla.
        Son circulos concentricos con muy poca opacidad que juntos simulan un gradiente.
        El sin() hace que el brillo oscile suavemente (period = 2 segundos),
        como si el portal al Upside Down "respirara".
        """
        cx, cy = SCREEN_W // 2, SCREEN_H // 2
        pulso  = 0.33 + 0.11 * math.sin(self.t_anim * 0.45)

        for r in range(400, 0, -38):
            a = int(pulso * (400 - r) * 0.033)
            if a < 1:
                continue
            s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (20, 7, 3, a), (r, r), r)   # rojo oscuro calidp
            screen.blit(s, (cx - r, cy - r))


    # ── componente reutilizable: banner del titulo ───────────────

    def _banner_titulo(self, y=8):
        """
        El letrero "STRANGERTEC" con efecto de neon.
        self.flicker modifica el color del texto: cuando es 1.0 el rojo es pleno,
        cuando baja el letrero se oscurece como un tubo de neon que falla.
        El flicker ocurre aleatoriamente en actualizar() con 0.3% de probabilidad.
        """
        # fondo oscuro del banner
        rect_banner = pygame.Rect(30, y, SCREEN_W - 60, 66)
        pygame.draw.rect(screen, (10, 4, 4), rect_banner, border_radius=8)
        pygame.draw.rect(screen, C_RED_DIM, rect_banner, 1, border_radius=8)

        # glow difuso que pulsa independientemente del flicker
        pulso = 0.5 + 0.5 * math.sin(self.t_anim * 1.1)
        ga    = int(self.flicker * pulso * 52)
        for gx in range(110, SCREEN_W - 90, 52):
            efecto_brillo(screen, gx, y + 33, 27, C_RED, ga // 4)

        # color del texto: mas oscuro cuando flicker es bajo
        fl = self.flicker
        color_titulo = (max(25, int(215 * fl)),   # componente rojo
                        max(4,  int(25  * fl)),   # componente verde
                        max(4,  int(25  * fl)))   # componente azul

        parte1  = FT.render("STRANGER", True, color_titulo)
        separad = FT.render(" - ",      True, C_RED_DIM)
        parte2  = FT.render("TEC",      True, color_titulo)
        ancho_total = parte1.get_width() + separad.get_width() + parte2.get_width()
        x_inicio    = SCREEN_W // 2 - ancho_total // 2

        screen.blit(parte1,  (x_inicio, y + 3))
        screen.blit(separad, (x_inicio + parte1.get_width(), y + 3))
        screen.blit(parte2,  (x_inicio + parte1.get_width() + separad.get_width(), y + 3))

        # subtitulo mas pequeno debajo del titulo
        sub = Fti.render(
            "MORSE TRANSLATOR  -  CE-1104 Fundamentos de Sistemas Computacionales  -  ITCR  I Sem. 2026",
            True, C_GRAY)
        screen.blit(sub, (SCREEN_W // 2 - sub.get_width() // 2, y + 53))


    # ============================================================
    # PANTALLA DE CONFIGURACION
    #
    # Segun el enunciado del proyecto esta pantalla debe permitir:
    #   - Seleccionar la unidad de tiempo (A=0.2s o B=0.3s)
    #   - Seleccionar el modo (Local o Versus)
    #   - Seleccionar el modo de juego (Escucha+Tx o Tx Simple)
    #   - Ver y modificar las 15 frases del juego
    #   - Conectar al Pico W por serial
    # ============================================================

    def _dibujar_config(self):
        self._banner_titulo(y=10)

        # panel contenedor de toda la configuracion
        pr = pygame.Rect(22, 90, SCREEN_W - 44, SCREEN_H - 108)
        fondo_panel(screen, pr)
        y = 104

        # ── fila superior: los 3 grupos de configuracion juntos ──
        self._grupo_opciones(
            titulo="UNIDAD DE TIEMPO",
            opciones=["A  (0.2 s)", "B  (0.3 s)"],
            sel=self.sel_unidad, tag="unidad",
            x=40, y=y, ancho=158)

        self._grupo_opciones(
            titulo="MODO HARDWARE",
            opciones=["Local  (USB)", "Versus (WiFi)"],
            sel=self.sel_modo, tag="modo",
            x=425, y=y, ancho=170)

        self._grupo_opciones(
            titulo="MODO DE JUEGO",
            opciones=["Escucha y Tx", "Tx Simple"],
            sel=self.sel_juego, tag="juego",
            x=840, y=y, ancho=168)

        y += 92

        # ── seccion serial ───────────────────────────────────────
        pygame.draw.line(screen, C_BORDER, (40, y - 5), (SCREEN_W - 40, y - 5), 1)
        screen.blit(FH.render("CONEXION SERIAL  (USB al Pico W)", True, C_GOLD), (40, y))
        y += 24

        screen.blit(Fsm.render(f"Puerto: {self.puerto_serial or 'No detectado'}", True, C_CREAM), (40, y))
        btn_conn = pygame.Rect(268, y - 2, 128, 24)
        boton(screen, btn_conn, "CONECTAR", Fti,
              C_GREEN, C_GRN_DIM, C_GREEN, hover=btn_conn.collidepoint(self.pos_mouse))
        self._botones["conectar"] = btn_conn

        if self.msg_serial:
            screen.blit(Fti.render(self.msg_serial, True, self.color_msg_serial), (410, y + 2))
        y += 36

        # ── seccion de las 15 frases editables ───────────────────
        pygame.draw.line(screen, C_BORDER, (40, y - 5), (SCREEN_W - 40, y - 5), 1)
        screen.blit(FH.render(
            "FRASES DEL JUEGO  (click en una frase para editarla  -  max 16 caracteres)",
            True, C_GOLD), (40, y))

        # leyenda del codigo Morse debajo del titulo de la seccion
        leg = Fti.render(
            "punto(.) = 1 unidad  |  raya(-) = 3 unidades  |  entre letras = 3 uds  |  entre palabras = 7 uds",
            True, C_GRAY)
        screen.blit(leg, (40, y + 22))
        y += 38

        # dibujamos las 15 frases en 3 columnas de 5 (5 por columna)
        ANCHO_COL = (SCREEN_W - 80) // 3
        self._botones["frases"] = []   # lista de (rect, indice) para detectar clicks
        y_cols = [y, y, y]             # posicion Y actual de cada columna

        for i, frase in enumerate(self.frases):
            col    = i % 3                       # en que columna va (0, 1 o 2)
            cx     = 40 + col * ANCHO_COL        # posicion X de la columna
            ry     = y_cols[col]                 # posicion Y actual de esa columna
            editando = (self.editando_frase == i)  # estamos editando esta frase?
            texto    = self.buf_edicion if editando else frase

            # caja de la frase
            rect_frase = pygame.Rect(cx, ry, ANCHO_COL - 10, 22)
            pygame.draw.rect(screen, (28, 16, 4) if editando else (16, 10, 3),
                             rect_frase, border_radius=4)
            pygame.draw.rect(screen,
                             C_LED_ON if editando else C_BORDER,
                             rect_frase, 2 if editando else 1, border_radius=4)

            # numero de la frase a la izquierda
            ns = Fti.render(f"{i+1:02d}.", True, C_GOLD)
            screen.blit(ns, (cx + 3, ry + 4))

            # texto de la frase con cursor parpadeante si se esta editando
            display = texto + ("|" if editando and self.cursor_visible else "")
            ts = Fsm.render(display, True, C_LED_ON if editando else C_CREAM)
            screen.blit(ts, (cx + 26, ry + 3))

            # codigo Morse de la frase (en gris a la derecha)
            codigo_prev = " ".join(MORSE.get(c, '') for c in frase.upper() if c != ' ')
            if len(codigo_prev) > 30:
                codigo_prev = codigo_prev[:27] + "..."
            cp = Fti.render(codigo_prev, True, (48, 48, 58))
            screen.blit(cp, (cx + ANCHO_COL - 12 - cp.get_width(), ry + 6))

            # si estamos editando, mostrar el Morse de lo que se escribe
            if editando:
                m2 = " ".join(MORSE.get(c, '') for c in texto.upper() if c != ' ')
                screen.blit(Fti.render(m2[:80], True, C_LED_ON), (cx, ry + 23))
                y_cols[col] += 44   # la frase en edicion ocupa mas espacio
            else:
                y_cols[col] += 26

            self._botones["frases"].append((rect_frase, i))

        y = max(y_cols) + 10

        # ── boton de iniciar ─────────────────────────────────────
        pygame.draw.line(screen, C_BORDER, (40, y - 5), (SCREEN_W - 40, y - 5), 1)
        y += 6
        rect_inicio = pygame.Rect(SCREEN_W // 2 - 135, y, 270, 46)
        boton(screen, rect_inicio, "INICIAR JUEGO", FS,
              C_RED, C_RED_DIM, C_RED,
              hover=rect_inicio.collidepoint(self.pos_mouse), brillo=True)
        # glow pulsante adicional alrededor del boton de iniciar
        pulso = 0.5 + 0.5 * math.sin(self.t_anim * 3.0)
        efecto_brillo(screen, rect_inicio.centerx, rect_inicio.centery,
                      68, C_RED, int(pulso * 42))
        self._botones["iniciar"] = rect_inicio

        h = Fti.render("o presiona  ENTER  para iniciar", True, C_GRAY)
        screen.blit(h, (SCREEN_W // 2 - h.get_width() // 2, y + 52))

    def _grupo_opciones(self, titulo, opciones, sel, tag, x, y, ancho=165):
        """
        Dibuja un grupo de botones de seleccion exclusiva (como radio buttons).
        Solo uno puede estar activo a la vez.
        El activo tiene fondo naranja, borde brillante y un puntito indicador.
        El hover cambia el borde a dorado para mostrar que es clickeable.
        Retorna los rects para que _manejar_click() pueda detectar los clicks.
        """
        screen.blit(Fti.render(titulo, True, C_GOLD), (x, y))
        y += 16

        rects = []
        for i, opcion in enumerate(opciones):
            rect = pygame.Rect(x + i * (ancho + 6), y, ancho, 28)
            activo = (i == sel)
            hover  = rect.collidepoint(self.pos_mouse)

            # fondo: naranja oscuro si activo, casi negro si no
            pygame.draw.rect(screen,
                             (40, 20, 4) if activo else (13, 8, 3),
                             rect, border_radius=5)

            # borde: naranja=activo, dorado=hover, gris=inactivo
            color_borde = C_LED_ON if activo else (C_GOLD if hover else C_GRAY)
            pygame.draw.rect(screen, color_borde,
                             rect, 2 if activo else 1, border_radius=5)

            # efectos del boton activo
            if activo:
                efecto_brillo(screen, rect.centerx, rect.centery, 20, C_LED_ON, 28)
                # puntito indicador en el lado izquierdo
                pygame.draw.circle(screen, C_LED_ON, (rect.x + 11, rect.centery), 4)

            # texto del boton
            color_texto = C_LED_ON if activo else (C_CREAM if hover else C_GRAY)
            lbl = Fsm.render(opcion, True, color_texto)
            screen.blit(lbl, (rect.centerx - lbl.get_width()  // 2,
                               rect.centery - lbl.get_height() // 2))
            rects.append((rect, i))

        self._botones[f"sel_{tag}"] = rects


    # ============================================================
    # PANTALLA DE JUEGO
    #
    # Segun el enunciado debe mostrar:
    #   - Panel del abecedario (los LEDs) con las 3 filas
    #   - La ronda actual y el modo de juego
    #   - La entrada Morse del jugador con buffer visual
    #   - El puntaje en tiempo real de ambos jugadores
    #   - Barra de progreso de cuantas letras lleva correctas
    # ============================================================

    def _dibujar_juego(self):
        self._banner_titulo(y=4)

        # ── BLOQUE 1: panel de LEDs de la maqueta ───────────────

        panel_leds = pygame.Rect(20, 76, SCREEN_W - 40, 202)
        fondo_panel(screen, panel_leds, color_borde=(52, 38, 7))

        # titulo del panel
        pt = Fsm.render("PANEL DE LETRAS  -  MAQUETA (pared de luces)", True, C_GOLD)
        screen.blit(pt, (panel_leds.centerx - pt.get_width() // 2, 81))

        # indicador animado: punto rojo parpadeante = reproduciendo la frase
        if self.reproduciendo:
            # el alpha oscila entre 1 y 255 con el sin(), creando el efecto de parpadeo
            a  = int(128 + 127 * math.sin(self.t_anim * 9))
            s  = pygame.Surface((8, 8), pygame.SRCALPHA)
            pygame.draw.circle(s, (*C_RED, a), (4, 4), 4)
            screen.blit(s, (panel_leds.right - 140, 80))
            screen.blit(Fti.render("REPRODUCIENDO...", True, C_RED), (panel_leds.right - 129, 79))
        else:
            # punto verde fijo = listo, el jugador puede escribir
            pygame.draw.circle(screen, C_GREEN, (panel_leds.right - 140, 83), 4)
            screen.blit(Fti.render("LISTO", True, C_GREEN), (panel_leds.right - 129, 79))

        # dibujar las 3 filas de LEDs
        self._fila_leds(ROW1, y_centro=107, panel=panel_leds, tamano=13)  # letras impares
        self._fila_leds(ROW2, y_centro=144, panel=panel_leds, tamano=13)  # letras pares
        self._fila_leds(ROW3, y_centro=180, panel=panel_leds, tamano=11)  # numeros y signos

        # boton para repetir la reproduccion de la frase
        btn_rep = pygame.Rect(panel_leds.right - 150, 227, 140, 24)
        boton(screen, btn_rep, "REPRODUCIR", Fti,
              C_GREEN, C_GRN_DIM, C_GREEN, hover=btn_rep.collidepoint(self.pos_mouse))
        self._botones["reproducir"] = btn_rep

        # ── BLOQUE 2: info de la ronda actual ───────────────────

        y = 288
        ri = FH.render(f"RONDA {self.num_ronda}   -   JUGADOR A (teclado)", True, C_RED)
        screen.blit(ri, (SCREEN_W // 2 - ri.get_width() // 2, y))
        y += 24

        # la frase: visible en modo Transmision Simple, oculta en modo Escucha
        if self.sel_juego == 1:
            # modo Transmision Simple: el jugador VE la frase y la transcribe en Morse
            fs = FM.render(f"FRASE  ->  {self.frase}", True, C_CREAM)
        else:
            # modo Escucha: la frase solo llega por audio y LEDs, hay que descifrarla
            fs = FM.render("Descifra la frase por las luces y el sonido  (modo oculto)", True, C_GRAY)
        screen.blit(fs, (SCREEN_W // 2 - fs.get_width() // 2, y))
        y += 30

        # ── BLOQUE 3: panel de entrada Morse ─────────────────────

        panel_morse = pygame.Rect(20, y, SCREEN_W - 40, 180)
        fondo_panel(screen, panel_morse, color_borde=C_GREEN)

        y2 = y + 10
        jh = FH.render(
            "JUGADOR A - ENTRADA MORSE   [ESPACIO=punto/raya]   [ENTER=enviar]",
            True, C_GREEN)
        screen.blit(jh, (panel_morse.centerx - jh.get_width() // 2, y2))
        y2 += 30

        # visualizacion grafica del buffer: circulos=puntos, rectangulos=rayas
        # es mas intuitivo que mostrar solo ".-" en texto
        screen.blit(Fsm.render("Buffer:", True, C_GRAY), (45, y2 + 2))
        bx = 118   # posicion X donde empieza el primer simbolo
        for simbolo in self.buf_morse:
            if simbolo == '.':
                pygame.draw.circle(screen, C_LED_ON, (bx + 5, y2 + 7), 5)
                bx += 18   # los puntos son mas angostos
            else:
                pygame.draw.rect(screen, C_LED_ON,
                                 pygame.Rect(bx, y2 + 2, 28, 10), border_radius=3)
                bx += 38   # las rayas son mas anchas

        # preview: que letra corresponde al buffer actual
        # si el buffer es ".-" muestra "-> A", dando feedback inmediato
        if self.buf_morse:
            prev = MORSE_INV.get(self.buf_morse, '?')
            screen.blit(FH.render(f"-> {prev}", True, C_LED_ON), (bx + 8, y2))
        y2 += 28

        # texto decodificado en grande, con cursor parpadeante al final
        cursor = "|" if self.cursor_visible else " "
        ds = FB.render(self.texto_dec + cursor, True, C_CREAM)
        screen.blit(ds, (45, y2))
        y2 += 46

        # barra de progreso: que tan bien va el jugador en tiempo real
        correctas = self._correctas_hasta_ahora()
        total_let = len(self.frase.replace(' ', ''))
        ancho_barra = 400
        x_barra     = panel_morse.centerx - ancho_barra // 2

        # fondo oscuro de la barra (la parte "vacia")
        pygame.draw.rect(screen, (24, 18, 6),
                         pygame.Rect(x_barra, y2, ancho_barra, 10), border_radius=4)

        # relleno verde proporcional a las letras correctas
        if total_let > 0:
            relleno = int(ancho_barra * correctas / total_let)
            pygame.draw.rect(screen, C_GREEN,
                             pygame.Rect(x_barra, y2, relleno, 10), border_radius=4)

        # borde de la barra
        pygame.draw.rect(screen, C_GRAY,
                         pygame.Rect(x_barra, y2, ancho_barra, 10), 1, border_radius=4)

        # texto del progreso debajo de la barra
        pg = Fti.render(f"Progreso: {correctas}/{total_let} letras correctas", True, C_GRAY)
        screen.blit(pg, (panel_morse.centerx - pg.get_width() // 2, y2 + 12))

        # ── BLOQUE 4: puntajes y boton de enviar ─────────────────

        y_puntajes = y + panel_morse.height + 8
        panel_punt = pygame.Rect(20, y_puntajes, SCREEN_W - 40, 54)
        fondo_panel(screen, panel_punt)

        # puntaje Jugador A a la izquierda
        screen.blit(FS.render(f"JUGADOR A:  {self.puntaje_a} pts", True, C_CREAM),
                    (58, y_puntajes + 12))

        # puntaje Jugador B a la derecha (llega del Pico por serial)
        screen.blit(FS.render(f"JUGADOR B:  {self.puntaje_b} pts", True, C_GRAY),
                    (SCREEN_W // 2 + 52, y_puntajes + 12))

        # boton ENVIAR en el centro
        btn_env = pygame.Rect(SCREEN_W // 2 - 105, y_puntajes + 5, 210, 40)
        hov_env = btn_env.collidepoint(self.pos_mouse)
        boton(screen, btn_env, "ENVIAR  [ENTER]", FH,
              C_GREEN, C_GRN_DIM, C_GREEN, hover=hov_env, brillo=hov_env)
        self._botones["enviar"] = btn_env

        # instrucciones al pie de la pantalla
        ins = Fti.render(
            "ESPACIO corto=punto  /  ESPACIO largo=raya  /  pausa=confirma letra  /  BACKSPACE=borrar",
            True, C_GRAY)
        screen.blit(ins, (SCREEN_W // 2 - ins.get_width() // 2, SCREEN_H - 15))

    def _fila_leds(self, letras, y_centro, panel, tamano):
        """
        Dibuja una fila de LEDs distribuidos uniformemente en el panel.
        Calcula el espaciado automaticamente para que quepan todos centrados.
        Guarda la posicion de cada LED en self.posicion_led para que
        _confirmar_letra() pueda tirar particulas exactamente en ese punto.
        """
        n        = len(letras)
        espacio  = panel.width - 46
        sep      = min(espacio // max(n - 1, 1), 68)   # separacion entre LEDs
        total    = sep * (n - 1)
        x_inicio = panel.centerx - total // 2          # centrar la fila

        for i, letra in enumerate(letras):
            cx = x_inicio + i * sep
            cy = y_centro
            self.posicion_led[letra] = (cx, cy)   # guardar para las particulas
            led_visual(screen, cx, cy, letra, letra in self.leds_encendidos, tamano)


    # ============================================================
    # PANTALLA DE RESULTADOS
    #
    # Segun el enunciado debe mostrar:
    #   - Puntaje de cada jugador
    #   - El jugador ganador de la ronda
    #   - Luego seleccionar nueva frase para la siguiente ronda
    # ============================================================

    def _dibujar_resultados(self):
        self._banner_titulo(y=12)

        pr = pygame.Rect(58, 92, SCREEN_W - 116, SCREEN_H - 138)
        fondo_panel(screen, pr, color_borde=C_RED)

        y = 106
        texto_centrado(screen, f"RESULTADOS  RONDA {self.num_ronda}",
                       FS, C_GOLD, SCREEN_W // 2, y)
        y += 42

        # tabla con los resultados de esta ronda
        for r in self.resultados:
            # frase que habia que escribir
            screen.blit(FH.render(f"Frase:    {r['frase']}", True, C_GOLD), (108, y))
            y += 24

            # lo que escribio el jugador
            escrito = r['escrito'] if r['escrito'] else "(sin respuesta)"
            screen.blit(FH.render(f"Tu resp.: {escrito}", True, C_CREAM), (108, y))
            y += 24

            # comparacion letra por letra (verde=correcto, rojo=incorrecto)
            self._comparar_letras(r['frase'], r['escrito'], 108, y)
            y += 32

            # puntaje obtenido
            screen.blit(FH.render(f"Puntaje:  {r['puntos']} pts", True, C_GREEN), (108, y))
            y += 36

        # linea separadora
        pygame.draw.line(screen, C_GOLD, (pr.x + 16, y), (pr.right - 16, y), 1)
        y += 12

        # totales acumulados de ambos jugadores
        texto_centrado(screen, f"TOTAL JUGADOR A:  {self.puntaje_a} pts",
                       FS, C_CREAM, SCREEN_W // 2, y)
        y += 32
        texto_centrado(screen, f"TOTAL JUGADOR B:  {self.puntaje_b} pts",
                       FS, C_GRAY, SCREEN_W // 2, y)
        y += 48

        # anuncio del ganador con glow pulsante
        if   self.puntaje_a > self.puntaje_b: wt, wc = "GANA JUGADOR A", C_LED_ON
        elif self.puntaje_b > self.puntaje_a: wt, wc = "GANA JUGADOR B", C_GREEN
        else:                                  wt, wc = "EMPATE",          C_BLUE

        pulso = 0.6 + 0.4 * math.sin(self.t_anim * 2.4)
        efecto_brillo(screen, SCREEN_W // 2, y + 20, 158, wc, int(pulso * 38))
        texto_centrado(screen, wt, FB, wc, SCREEN_W // 2, y)
        y += 60

        # botones para continuar
        btn_nueva = pygame.Rect(SCREEN_W // 2 - 268, y, 235, 44)
        boton(screen, btn_nueva, "NUEVA RONDA", FH,
              C_GREEN, C_GRN_DIM, C_GREEN,
              hover=btn_nueva.collidepoint(self.pos_mouse),
              brillo=btn_nueva.collidepoint(self.pos_mouse))
        self._botones["nueva_ronda"] = btn_nueva

        btn_cfg = pygame.Rect(SCREEN_W // 2 + 33, y, 235, 44)
        boton(screen, btn_cfg, "CONFIGURACION", FH,
              C_RED, C_RED_DIM, C_RED, hover=btn_cfg.collidepoint(self.pos_mouse))
        self._botones["config"] = btn_cfg

        h = Fti.render("ENTER = nueva ronda", True, C_GRAY)
        screen.blit(h, (SCREEN_W // 2 - h.get_width() // 2, y + 50))

    def _comparar_letras(self, original, intento, x, y):
        """
        Dibuja una caja por cada letra de la frase original.
        Verde con 'v' si el jugador la escribio correcta en esa posicion.
        Rojo con 'x' si no la escribio o se equivoco.
        Esto le da al jugador retroalimentacion clara de donde estuvo bien y donde no.
        """
        orig_limpio = original.replace(' ', '').upper()
        int_limpio  = intento.replace(' ', '').upper()
        cx = x

        for i, letra in enumerate(orig_limpio):
            correcto = i < len(int_limpio) and int_limpio[i] == letra
            color    = C_GREEN if correcto else C_RED

            # caja con fondo semi-transparente
            caja = pygame.Rect(cx, y, 23, 26)
            s    = pygame.Surface((23, 26), pygame.SRCALPHA)
            s.fill((*color, 36))
            screen.blit(s, caja)
            pygame.draw.rect(screen, color, caja, 1, border_radius=3)

            # la letra original dentro de la caja
            ls = Fti.render(letra, True, color)
            screen.blit(ls, (cx + 11 - ls.get_width() // 2, y + 2))

            # v=correcto o x=incorrecto debajo de la letra
            vs = Fti.render("v" if correcto else "x", True, color)
            screen.blit(vs, (cx + 11 - vs.get_width() // 2, y + 14))

            cx += 27   # avanzar al siguiente espacio


    # ============================================================
    # MANEJO DE EVENTOS
    #    Pygame nos manda eventos en una cola cada frame.
    #    Los procesamos uno por uno: teclado, mouse, cerrar ventana.
    # ============================================================

    def procesar_evento(self, ev):
        """
        Procesa un evento de pygame.
        Retorna False solo cuando el usuario cierra la ventana,
        lo que hace que el loop principal termine.
        """
        if ev.type == pygame.QUIT:
            return False   # salir del loop principal

        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            self._manejar_click(ev.pos)

        if ev.type == pygame.KEYDOWN:
            self._manejar_tecla_abajo(ev.key, ev.unicode)

        if ev.type == pygame.KEYUP:
            self._manejar_tecla_arriba(ev.key)

        return True

    def _manejar_click(self, pos):
        """
        Gestiona los clicks del mouse.
        Revisa en self._botones cuales rectangulos tiene activos
        y ejecuta la accion correspondiente al que fue clickeado.
        """
        b = self._botones   # alias corto para escribir menos

        if self.estado == ST_CONFIG:
            # clicks en los grupos de opciones
            for tag in ("unidad", "modo", "juego"):
                for rect, idx in b.get(f"sel_{tag}", []):
                    if rect.collidepoint(pos):
                        SND_CLICK.play()
                        if tag == "unidad": self.sel_unidad = idx
                        if tag == "modo":   self.sel_modo   = idx
                        if tag == "juego":  self.sel_juego  = idx

            if b.get("conectar") and b["conectar"].collidepoint(pos):
                self.conectar_serial()

            if b.get("iniciar") and b["iniciar"].collidepoint(pos):
                self.iniciar_juego()

            # click en una frase para editarla
            for rect_frase, idx in b.get("frases", []):
                if rect_frase.collidepoint(pos):
                    if self.editando_frase == idx:
                        # click en la misma que ya estaba editando = confirmar
                        self.editando_frase = -1
                    else:
                        # click en otra = empezar a editarla
                        self.editando_frase = idx
                        self.buf_edicion    = self.frases[idx]
                    SND_CLICK.play()
                    break

        elif self.estado == ST_GAME:
            if b.get("reproducir") and b["reproducir"].collidepoint(pos):
                self.reproducir_de_nuevo()
            if b.get("enviar") and b["enviar"].collidepoint(pos):
                self.enviar_respuesta()

        elif self.estado == ST_RESULTS:
            if b.get("nueva_ronda") and b["nueva_ronda"].collidepoint(pos):
                SND_CLICK.play()
                self.num_ronda += 1
                self.resultados  = []
                self._nueva_ronda()
            if b.get("config") and b["config"].collidepoint(pos):
                SND_CLICK.play()
                self.estado   = ST_CONFIG
                self._botones = {}

    def _manejar_tecla_abajo(self, tecla, caracter):
        """
        Maneja las teclas que el jugador presiona.

        En CONFIG: ENTER para iniciar, y cualquier letra si esta editando una frase
        En GAME:   ESPACIO para Morse, ENTER para enviar, BACKSPACE para borrar
        En RESULTS: ENTER para nueva ronda
        """
        # si estamos editando una frase en CONFIG, capturar el teclado para la edicion
        if self.estado == ST_CONFIG and self.editando_frase >= 0:
            if tecla in (pygame.K_RETURN, pygame.K_ESCAPE):
                # ENTER = confirmar la edicion, ESCAPE = cancelar
                if tecla == pygame.K_RETURN and self.buf_edicion.strip():
                    # guardar la frase editada (en mayusculas, max 16 chars)
                    self.frases[self.editando_frase] = self.buf_edicion.strip().upper()[:16]
                self.editando_frase = -1
            elif tecla == pygame.K_BACKSPACE:
                self.buf_edicion = self.buf_edicion[:-1]   # borrar ultimo caracter
            elif caracter.isprintable() and len(self.buf_edicion) < 16:
                self.buf_edicion += caracter.upper()       # agregar el caracter
            return   # no procesar mas teclas mientras se edita

        # teclas normales segun el estado
        if self.estado == ST_CONFIG:
            if tecla == pygame.K_RETURN:
                self.iniciar_juego()

        elif self.estado == ST_GAME:
            if tecla == pygame.K_SPACE:
                self.espacio_presionado()   # inicio de pulsacion Morse

            elif tecla == pygame.K_RETURN:
                self.enviar_respuesta()     # mandar la respuesta

            elif tecla == pygame.K_BACKSPACE:
                # borrar el ultimo caracter del texto decodificado
                if self.texto_dec:
                    self.texto_dec = self.texto_dec[:-1]
                self.buf_morse = ""   # limpiar tambien el buffer pendiente
                SND_CLICK.play()

        elif self.estado == ST_RESULTS:
            if tecla == pygame.K_RETURN:
                SND_CLICK.play()
                self.num_ronda += 1
                self.resultados  = []
                self._nueva_ronda()

    def _manejar_tecla_arriba(self, tecla):
        """
        Maneja cuando el jugador suelta una tecla.
        Solo nos interesa el ESPACIO en el estado GAME:
        cuando lo suelta es cuando medimos cuanto lo tuvo presionado
        y decidimos si fue punto o raya.
        """
        if self.estado == ST_GAME and tecla == pygame.K_SPACE:
            self.espacio_soltado()


# ============================================================
# 15. LOOP PRINCIPAL
#
#     Este es el "corazon" de cualquier programa pygame.
#     El loop corre 60 veces por segundo y en cada iteracion
#     hace exactamente 3 cosas, siempre en el mismo orden:
#
#       1. EVENTOS: leer lo que hizo el usuario
#       2. LOGICA:  actualizar el estado del juego
#       3. DIBUJO:  renderizar la pantalla
#
#     clock.tick(FPS) pone a dormir el programa el tiempo
#     necesario para no superar los 60 FPS y no quemar la CPU.
# ============================================================

def main():
    juego   = Game()
    corriendo = True

    while corriendo:

        # paso 1: leer todos los eventos que ocurrieron desde el ultimo frame
        for evento in pygame.event.get():
            corriendo = juego.procesar_evento(evento)

        # paso 2: actualizar la logica (dt = ms del frame anterior)
        dt = clock.get_time()
        juego.actualizar(dt)

        # paso 3: dibujar todo y mostrar el frame
        juego.dibujar()

        # paso 4: esperar lo necesario para mantener exactamente 60 FPS
        clock.tick(FPS)

    # limpieza al salir del loop
    pygame.mixer.quit()   # liberar el audio
    pygame.quit()         # liberar los recursos graficos
    sys.exit()            # cerrar el proceso


# esto solo corre si ejecutamos el archivo directamente con python
# si alguien importara este archivo como modulo, main() no correria automaticamente
if __name__ == "__main__":
    main()