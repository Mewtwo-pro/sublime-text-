#!/bin/bash

# Leer el término de búsqueda directamente desde el portapeles[cite: 2]
termino=$(xclip -selection clipboard -o)

# Limpiar espacios en blanco o saltos de línea al inicio/final[cite: 2]
termino=$(echo "$termino" | xargs)

# Validar que el portapeles no esté vacío[cite: 2]
if [ -z "$termino" ]; then
    echo "El portapeles está vacío o no contiene texto."[cite: 2]
    exit 1
fi

# Comprobar si el último carácter es '/'
if [[ "$termino" == */ ]]; then
    # Remover la barra diagonal final para la búsqueda de carpetas
    limpio="${termino%/}"
    
    # Buscar directorios y guardar los resultados en un array[cite: 2]
    mapfile -t resultados < <(find . -maxdepth 1 -type d -iname "${limpio}*" ! -path . | sed 's|^\./||')
    tipo="directorio"
else
    # Buscar archivos y guardar los resultados en un array
    mapfile -t resultados < <(find . -maxdepth 1 -type f -iname "${termino}*" | sed 's|^\./||')
    tipo="archivo"
fi

# Contar cuántos resultados hay[cite: 2]
total=${#resultados[@]}

if [ $total -eq 0 ]; then
    echo "No se encontraron coincidencias para '$termino' ($tipo)."[cite: 2]
elif [ $total -eq 1 ]; then
    echo "¡Coincidencia única: '${resultados[0]}'!"[cite: 2]
    
    if [ "$tipo" = "directorio" ]; then
        # Abrir la carpeta en el explorador de archivos (Linux Mint usa por defecto xdg-open o nemo)
        xdg-open "${resultados[0]}"
        echo "Carpeta '${resultados[0]}' abierta en el explorador de archivos."
    else
        # Abrir el archivo en Sublime Text
        subl "${resultados[0]}"
        echo "Archivo '${resultados[0]}' abierto en Sublime Text."
    fi
else
    echo "Hay más de una coincidencia ($total resultados) para el $tipo:"[cite: 2]
    for r in "${resultados[@]}"; do
        echo " - $r"[cite: 2]
    done
fi