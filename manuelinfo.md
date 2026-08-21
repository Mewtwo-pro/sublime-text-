## local server escucha comandos
# version de chilenito
```
rm -f /tmp/f; mkfifo /tmp/f
cat /tmp/f | /bin/bash 2>&1 | nc -lk 1234 > /tmp/f 
```

## acer una prueva y mandar un comando
```
 echo "pwd" | nc localhost 1234
```
## local server escucha y muestra comandos

```
mkfifo /tmp/mi_terminal_fifo
while true; do
    if read line < /tmp/mi_terminal_fifo; then
        echo "Ejecutando: $line"
        eval "$line"
    fi
done
```
## prueva mandar un comando al server 

```
echo "ls -la" > /tmp/mi_terminal_fifo
```
