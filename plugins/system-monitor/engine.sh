#!/bin/zsh
# Silnik wtyczki: czyta żądania JSON po jednej linii ze standardowego wejścia i odpowiada JSON-em.
# Protokół: {"id":1,"method":"stats","params":null}  →  {"id":1,"result":{…}}
# Tylko polecenia wbudowane w macOS, bez uprawnień administratora.
export LC_ALL=C

info() {
  printf '{"chip":"%s","perf":%s,"eff":%s,"cores":%s,"memTotal":%s,"os":"%s"}' \
    "$(sysctl -n machdep.cpu.brand_string | tr -d '"\\')" \
    "$(sysctl -n hw.perflevel0.logicalcpu 2>/dev/null || echo 0)" \
    "$(sysctl -n hw.perflevel1.logicalcpu 2>/dev/null || echo 0)" \
    "$(sysctl -n hw.ncpu)" "$(sysctl -n hw.memsize)" "$(sw_vers -productVersion)"
}

# $1: -r (według procesora) albo -m (według pamięci)
procs() {
  ps -Aceo pid=,pcpu=,rss=,comm= $1 | head -8 | awk '{pid=$1; cpu=$2; rss=$3; $1=$2=$3=""; sub(/^ +/,""); gsub(/["\\]/,""); printf "%s[%d,%.1f,%.0f,\"%s\"]", (NR>1?",":""), pid, cpu, rss*1024, $0}'
}

stats() {
  local cpu mem swap pressure gpu disk net battery health boot
  # drugi pomiar iostat to obciążenie z ostatniej sekundy, nie średnia od startu
  cpu=$(iostat -n 0 -c 2 -w 1 | tail -1 | awk '{printf "{\"user\":%d,\"system\":%d,\"load\":[%s,%s,%s]}", $1, $2, $4, $5, $6}')
  mem=$(vm_stat | awk -v total="$(sysctl -n hw.memsize)" '
    /page size of/ { match($0, /page size of [0-9]+/); ps = substr($0, RSTART + 13, RLENGTH - 13) }
    /^Pages wired down/ { wired = $4 + 0 }
    /^Pages occupied by compressor/ { comp = $5 + 0 }
    /^Pages purgeable/ { purge = $3 + 0 }
    /^File-backed pages/ { file = $3 + 0 }
    /^Anonymous pages/ { anon = $3 + 0 }
    END { a = (anon - purge) * ps; w = wired * ps; c = comp * ps;
      printf "{\"total\":%.0f,\"app\":%.0f,\"wired\":%.0f,\"compressed\":%.0f,\"cached\":%.0f,\"used\":%.0f}", total, a, w, c, (file + purge) * ps, a + w + c }')
  swap=$(sysctl -n vm.swapusage | sed -E 's/.*used = ([0-9.]+)M.*/\1/' | awk '{printf "%.0f", $1 * 1048576}')
  pressure=$(sysctl -n kern.memorystatus_vm_pressure_level 2>/dev/null)
  gpu=$(ioreg -r -d 1 -w 0 -c IOAccelerator 2>/dev/null | awk '
    match($0, /"Device Utilization %"=[0-9]+/) { u = substr($0, RSTART + 23, RLENGTH - 23) }
    match($0, /"In use system memory"=[0-9]+/) { m = substr($0, RSTART + 23, RLENGTH - 23) }
    END { if (u == "") printf "null"; else printf "{\"util\":%d,\"memory\":%.0f}", u, m + 0 }')
  # na APFS cały kontener jest wspólny: zajęte = całość − wolne
  disk=$({ df -k /System/Volumes/Data 2>/dev/null || df -k /; } | awk 'NR==2 {printf "{\"total\":%.0f,\"used\":%.0f}", $2*1024, ($2-$4)*1024}')
  net=$(netstat -ibn | awk '$1 ~ /^en/ && $3 ~ /Link/ {rx += $7; tx += $10} END {printf "{\"rx\":%.0f,\"tx\":%.0f}", rx, tx}')
  health=$(ioreg -rn AppleSmartBattery -w 0 2>/dev/null | awk '
    c == "" && match($0, /"CycleCount" = [0-9]+/) { c = substr($0, RSTART + 15, RLENGTH - 15) }
    n == "" && match($0, /"NominalChargeCapacity"=[0-9]+/) { n = substr($0, RSTART + 24, RLENGTH - 24) }
    d == "" && match($0, /"DesignCapacity"=[0-9]+/) { d = substr($0, RSTART + 17, RLENGTH - 17) }
    END { h = (d > 0 && n > 0) ? n * 100 / d : 0; printf "\"cycles\":%d,\"health\":%d", c + 0, (h > 100 ? 100 : h) }')
  battery=$(pmset -g batt | awk -v extra="$health" '/InternalBattery/ {
    match($0, /[0-9]+%/); p = substr($0, RSTART, RLENGTH - 1); s = "idle"
    if ($0 ~ /; discharging/) s = "discharging"; else if ($0 ~ /; (charging|finishing charge)/) s = "charging"; else if ($0 ~ /; charged/) s = "charged"
    t = ""; if (match($0, /[0-9]+:[0-9]+ remaining/)) t = substr($0, RSTART, RLENGTH - 10)
    printf "{\"percent\":%d,\"state\":\"%s\",\"time\":\"%s\",%s}", p, s, t, extra }')
  boot=$(sysctl -n kern.boottime | sed -E 's/^\{ sec = ([0-9]+),.*/\1/')
  printf '{"cpu":%s,"mem":%s,"swap":%s,"pressure":%s,"gpu":%s,"disk":%s,"net":%s,"battery":%s,"uptime":%s,"time":%s,"byCpu":[%s],"byMem":[%s]}' \
    "$cpu" "$mem" "${swap:-0}" "${pressure:-1}" "${gpu:-null}" "$disk" "$net" "${battery:-null}" \
    "$(( $(date +%s) - boot ))" "$(date +%s)" "$(procs -r)" "$(procs -m)"
}

printf '{"event":"ready","data":null}\n'
while IFS= read -r line; do
  id=$(printf '%s' "$line" | sed -E 's/.*"id":([0-9]+).*/\1/')
  method=$(printf '%s' "$line" | sed -E 's/.*"method":"([^"]*)".*/\1/')
  case "$method" in
    stats) printf '{"id":%s,"result":%s}\n' "$id" "$(stats)" ;;
    info)  printf '{"id":%s,"result":%s}\n' "$id" "$(info)" ;;
    *)     printf '{"id":%s,"error":"unknown method: %s"}\n' "$id" "$method" ;;
  esac
done
