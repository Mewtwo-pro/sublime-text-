#!/bin/bash

# Leer el término de búsqueda directamente desde el portapeles
termino=$(xclip -selection clipboard -o)

# Limpiar espacios en blanco o saltos de línea al inicio/final
termino=$(echo "$termino" | xargs)

# Validar que el portapeles no esté vacío
if [ -z "$termino" ]; then
    echo "El portapeles está vacío o no contiene texto."
    exit 1
fi

# Comprobar si el último carácter es '/'
if [[ "$termino" == */ ]]; then
    # Remover la barra diagonal final para la búsqueda de carpetas
    limpio="${termino%/}"
    
    # Buscar carpetas
    mapfile -t resultados < <(find . -maxdepth 1 -type d -iname "*${limpio}*" ! -path . | sed 's|^\./||')
    tipo="directorio"
else
    # Buscar archivos
    mapfile -t resultados < <(find . -maxdepth 1 -type f -iname "*${termino}*" | sed 's|^\./||')
    tipo="archivo"
fi

# Contar cuántos resultados hay
total=${#resultados[@]}

if [ $total -eq 0 ]; then
    echo "No se encontraron coincidencias para '$termino' ($tipo)."
elif [ $total -eq 1 ]; then
    echo "¡Coincidencia única encontrada: '${resultados[0]}'!"
    # Eliminar el archivo o directorio (usa -r para directorios)
    if [ "$tipo" = "directorio" ]; then
        rm -r "${resultados[0]}"
        echo "Directorio '${resultados[0]}' eliminado exitosamente."
    else
        rm "${resultados[0]}"
        echo "Archivo '${resultados[0]}' eliminado exitosamente."
    fi
else
    echo "Hay más de una coincidencia ($total resultados) para el $tipo:"
    for r in "${resultados[@]}"; do
        echo " - $r"
    done
    echo "No se eliminó ninguno por seguridad (múltiples coincidencias)."
fi