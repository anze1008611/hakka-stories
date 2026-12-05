#!/bin/bash
# usage: tts.sh <speaker> <speed> <text> <out.wav>
B=https://united-link-taiwanese-hakka-tts.hf.space
body=$(python3 -c 'import json,sys;print(json.dumps({"data":["yourtts-htia-240704","預設語者",None,sys.argv[1],"sixian",float(sys.argv[2]),sys.argv[3]]}))' "$1" "$2" "$3")
E=$(curl -sS -m 60 -X POST "$B/gradio_api/call/text_to_speech" -H 'Content-Type: application/json' -d "$body" | python3 -c "import json,sys;print(json.load(sys.stdin)['event_id'])")
R=$(curl -sS -m 180 "$B/gradio_api/call/text_to_speech/$E" | grep '^data:' | tail -1)
U=$(echo "${R:5}" | python3 -c "import json,sys;d=json.load(sys.stdin);print(d[2]['url'])")
echo "${R:5}" | python3 -c "import json,sys;d=json.load(sys.stdin);print(d[1])" > "$4.pinyin.txt"
curl -sS -m 60 -o "$4" "$U"
