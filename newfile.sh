#!/bin/bash

# Leer el nombre del archivo o carpeta directamente desde el portapeles
nombre=$(xclip -selection clipboard -o)

# Limpiar espacios en blanco o saltos de línea al inicio/final
nombre=$(echo "$nombre" | xargs)

# Validar que el portapeles no esté vacío
if [ -z "$nombre" ]; then
    echo "El portapeles está vacío o no contiene texto."
    exit 1
fi

# Comprobar si el último carácter es '/'
if [[ "$nombre" == */ ]]; then
    # Remover la barra diagonal final para el nombre de la carpeta
    limpio="${nombre%/}"
    
    # Crear la nueva carpeta
    mkdir -p "$limpio"
    echo "Carpeta '$limpio' creada exitosamente."
else
    # Crear el archivo vacío (o actualizar su fecha si ya existe)
    touch "$nombre"

    # Abrir el archivo creado con Sublime Text
    subl "$nombre"

    echo "Archivo '$nombre' creado y abierto en Sublime Text."
fi