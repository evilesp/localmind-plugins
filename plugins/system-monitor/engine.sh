#!/bin/zsh
# Silnik wtyczki: czyta żądania JSON po jednej linii ze standardowego wejścia i odpowiada JSON-em.
# Protokół: {"id":1,"method":"stats","params":null}  →  {"id":1,"result":{…}}
stats() {
  local cores load1 memtotal pagesize used free_pages active wired comp disk_total disk_used boot now up
  cores=$(sysctl -n hw.ncpu)
  load1=$(sysctl -n vm.loadavg | awk '{print $2}')
  memtotal=$(sysctl -n hw.memsize)
  pagesize=$(sysctl -n hw.pagesize)
  active=$(vm_stat | awk '/Pages active/ {gsub("\\.","",$3); print $3}')
  wired=$(vm_stat | awk '/Pages wired down/ {gsub("\\.","",$4); print $4}')
  comp=$(vm_stat | awk '/Pages occupied by compressor/ {gsub("\\.","",$5); print $5}')
  used=$(( (active + wired + comp) * pagesize ))
  read disk_total disk_used < <(df -k / | awk 'NR==2 {print $2*1024, $3*1024}')
  boot=$(sysctl -n kern.boottime | sed -E 's/^\{ sec = ([0-9]+),.*/\1/')
  now=$(date +%s); up=$(( now - boot ))
  printf '{"cores":%s,"load":%s,"memTotal":%s,"memUsed":%s,"diskTotal":%s,"diskUsed":%s,"uptime":%s}' \
    "$cores" "${load1:-0}" "$memtotal" "$used" "$disk_total" "$disk_used" "$up"
}
printf '{"event":"ready","data":null}\n'
while IFS= read -r line; do
  id=$(printf '%s' "$line" | sed -E 's/.*"id":([0-9]+).*/\1/')
  method=$(printf '%s' "$line" | sed -E 's/.*"method":"([^"]*)".*/\1/')
  case "$method" in
    stats) printf '{"id":%s,"result":%s}\n' "$id" "$(stats)" ;;
    *)     printf '{"id":%s,"error":"nieznana metoda: %s"}\n' "$id" "$method" ;;
  esac
done
