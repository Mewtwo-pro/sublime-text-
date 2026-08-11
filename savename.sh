#!/bin/bash

# Ruta del archivo JSON
json_path="/home/manuel/.config/sublime-text/Packages/User/data.json"

# Asegurarse de que el directorio de destino exista
mkdir -p "$(dirname "$json_path")"

# Asegurarse de que el archivo JSON exista y tenga un formato válido mínimo
if [ ! -f "$json_path" ]; then
    echo '{}' > "$json_path"
fi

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

if [ $total -eq 1 ]; then
    nombre_resultado="${resultados[0]}"
    
    # Si es un directorio, añadir '/' al final del nombre
    if [ "$tipo" = "directorio" ]; then
        nombre_resultado="${nombre_resultado}/"
    fi
    echo "¡Coincidencia única encontrada: '$nombre_resultado'!"
    jq --arg val "$nombre_resultado" '.name_a = $val' "$json_path" > "${json_path}.tmp" && mv "${json_path}.tmp" "$json_path"

else
    # Si hay 0 o más de 1 resultado, guardamos "none"
    jq '.name_a = "none"' "$json_path" > "${json_path}.tmp" && mv "${json_path}.tmp" "$json_path"

    if [ $total -eq 0 ]; then
        echo "No se encontraron coincidencias para '$termino' ($tipo). Se guardó 'none' en data.json."
    else
        echo "Hay más de una coincidencia ($total resultados) para el $tipo:"
        for r in "${resultados[@]}"; do
            echo " - $r"
        done
        echo "Se guardó 'none' en data.json por múltiples coincidencias."
    fi
fi