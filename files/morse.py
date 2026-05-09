# =============================================================
# morse.py — StrangerTEC Morse Translator
# Tabla Morse según convención del proyecto y utilidades
# =============================================================

# ---- Tabla Morse (convención del proyecto) ------------------
MORSE = {
    'A': '.-',    'B': '-...',  'C': '-.-.',  'D': '-..',
    'E': '.',     'F': '..-.',  'G': '--.',   'H': '....',
    'I': '..',    'J': '.---',  'K': '-.-',   'L': '.-..',
    'M': '--',    'N': '-.',    'O': '---',   'P': '.--.',
    'Q': '--.-',  'R': '.-.',   'S': '...',   'T': '-',
    'U': '..-',   'V': '...-',  'W': '.--',   'X': '-..-',
    'Y': '-.--',  'Z': '--..',

    '0': '-----', '1': '.----', '2': '..---', '3': '...--',
    '4': '....-', '5': '.....', '6': '-....', '7': '--...',
    '8': '---..', '9': '----.',

    '+': '.-.-.',  '-': '-....-',
    ' ': ' ',      # Espacio entre palabras
}

# Tabla inversa para decodificación
MORSE_INVERSO = {v: k for k, v in MORSE.items() if k != ' '}


def codificar(texto):
    """
    Convierte un texto en su representación Morse.
    Retorna lista de tuplas (caracter, codigo_morse).
    Los espacios se representan como (' ', ' ').
    
    Ejemplo: codificar("SI") -> [('S','...'), ('I','..')]
    """
    resultado = []
    texto = texto.upper()
    for char in texto:
        if char == ' ':
            resultado.append((' ', ' '))
        elif char in MORSE:
            resultado.append((char, MORSE[char]))
        # Caracteres no reconocidos se ignoran
    return resultado


def decodificar_simbolo(simbolo):
    """
    Convierte un código Morse (ej: '.-') en su carácter.
    Retorna el carácter o '?' si no se reconoce.
    """
    return MORSE_INVERSO.get(simbolo, '?')


def texto_a_morse_str(texto):
    """
    Convierte texto a string Morse legible.
    Ejemplo: "SI" -> "... .."
    """
    partes = []
    for char, codigo in codificar(texto):
        if char == ' ':
            partes.append('/')  # Separador de palabras visual
        else:
            partes.append(codigo)
    return ' '.join(partes)
