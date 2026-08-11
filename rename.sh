#!/bin/bash

# Ruta del archivo JSON
json_path="/home/manuel/.config/sublime-text/Packages/User/data.json"

# Verificar que el archivo JSON exista
if [ ! -f "$json_path" ]; then
    echo "El archivo data.json no existe en la ruta especificada."
    exit 1
fi

# Leer el valor de "name_a" desde el JSON usando jq
nombre_actual=$(jq -r '.name_a // "none"' "$json_path")

# Si es "none", no hacemos nada
if [ "$nombre_actual" = "none" ] || [ -z "$nombre_actual" ]; then
    echo "El valor de name_a es 'none' o está vacío. No se renombra nada."
    exit 0
fi

# Leer el nuevo nombre desde el portapeles
nuevo_nombre=$(xclip -selection clipboard -o)

# Limpiar espacios en blanco o saltos de línea al inicio/final del nuevo nombre
nuevo_nombre=$(echo "$nuevo_nombre" | xargs)

# Validar que el portapeles no esté vacío
if [ -z "$nuevo_nombre" ]; then
    echo "El portapeles está vacío, no se puede renombrar."
    exit 1
fi

# Comprobar si el nombre actual termina en '/' (lo que indica que es una carpeta)
if [[ "$nombre_actual" == */ ]]; then
    # Quitar la barra diagonal final para obtener el nombre real de la carpeta
    carpeta_limpia="${nombre_actual%/}"
    
    # Validar que la carpeta exista en el directorio actual
    if [ -d "$carpeta_limpia" ]; then
        mv "$carpeta_limpia" "$nuevo_nombre"
        echo "Directorio '$carpeta_limpia' renombrado exitosamente a '$nuevo_nombre'."
    else
        echo "Error: La carpeta '$carpeta_limpia' no existe en el directorio actual."
    fi
else
    # Si no tiene '/', es un archivo
    if [ -f "$nombre_actual" ]; then
        mv "$nombre_actual" "$nuevo_nombre"
        echo "Archivo '$nombre_actual' renombrado exitosamente a '$nuevo_nombre'."
    else
        echo "Error: El archivo '$nombre_actual' no existe en el directorio actual."
    fi
fi