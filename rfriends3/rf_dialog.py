#!/usr/bin/env python3
"""rfriends3 対話型シンプルUXラッパー（個人利用・ローカル限定）

流れ: 足場確認(ローカルデバイス申告) -> 候補提示(番組表を要約) ->
選択/予約(キーワード登録) -> rfriends3でダウンロード -> 再生ボタン提示
外部公開・共有・再配布はしない。認証情報は移植しない。
"""
import argparse, html, json, subprocess, sys, urllib.request
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

RF = Path.home()/"workspace/tools/rfriends3-local/app/rfriends3"
OUT = Path.home()/"workspace/your_files/rfriends3-dialog"
STATE = Path.home()/"workspace/tools/rfriends3-dialog/state.json"

def candidates(days=1, station="JOAK", keyword="ニュース"):
    rows=[]
    for d in range(days):
        dt=(date.today()+timedelta(days=d)).strftime("%Y%m%d")
        url=f"https://radiko.jp/v3/program/station/date/{dt}/{station}.xml"
        try:
            data=urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=20).read()
        except Exception as e:
            print(f"番組表取得失敗 {dt}: {e}"); continue
        root=ET.fromstring(data)
        for p in root.iter("prog"):
            title=p.findtext("title","")
            if keyword and keyword not in title: continue
            rows.append({"date":dt,"from":p.get("ftl"),"to":p.get("tol"),"title":title,"station":station})
    return rows

def reserve(title):
    kw=RF/"usr/kw/radiru_vod.dat"
    core=title.split("　")[0].strip()
    line=f"+{core},r1"
    text=kw.read_text(encoding="utf-8",errors="ignore") if kw.exists() else ":radiru_vod_ng\n\n:radiru_vod\n"
    if line not in text:
        kw.write_text(text.rstrip()+"\n"+line+"\n",encoding="utf-8")
    print(f"予約登録: {line}（{kw}）")
    return line

def download():
    # rfriends_exec.php は引数3個(argc=4)だと無効になるため2個で呼ぶ
    r=subprocess.run(["php","rfriends_exec.php","9","8,2,-1,2,"],
        cwd=RF/"script",capture_output=True,text=True,timeout=600)
    logs=sorted((RF/"usr/log").glob("*wdat_rec*.log"),key=lambda p:p.stat().st_mtime)
    tail=logs[-1].read_text(encoding="utf-8",errors="ignore")[-1500:] if logs else r.stdout[-1500:]
    print(tail)
    return tail

def recordings():
    exts={".m4a",".mp3",".aac",".wma",".ogg",".wav"}
    return sorted([p for p in (RF/"usr").rglob("*") if p.suffix.lower() in exts],
                  key=lambda p:p.stat().st_mtime,reverse=True)

def play_page():
    OUT.mkdir(parents=True,exist_ok=True)
    recs=recordings()
    items=""
    for p in recs[:20]:
        rel=p.relative_to(Path.home()/"workspace")
        items+=f'<li><p>{html.escape(p.name)}</p><audio controls preload="none" src="sandbox://workspace/{html.escape(str(rel))}"></audio></li>\n'
    if not items:
        items="<li>録音ファイルはまだありません。NHK APIがこの環境から403のため取得未完了です。</li>"
    page=f"""<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8">
<title>rfriends3 再生ボタン</title></head><body>
<h1>再生ボタン（個人利用・ローカル限定）</h1><ul>{items}</ul>
<p>公式聴き逃し: <a href="https://www.nhk.or.jp/radio/ondemand/detail.html?p=L6ZQ2NX1NL_01">NHKジャーナル最新回</a></p>
</body></html>"""
    f=OUT/"play.html"; f.write_text(page,encoding="utf-8")
    print(f"再生ページ: {f}（録音{len(recs)}件）")
    return f

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("cmd",choices=["candidates","reserve","download","play","status"])
    ap.add_argument("--foothold-device",default="")
    ap.add_argument("--foothold-confirmed",action="store_true")
    ap.add_argument("--keyword",default="ニュース")
    ap.add_argument("--title",default="")
    a=ap.parse_args()
    if a.cmd in ("reserve","download") and not (a.foothold_device and a.foothold_confirmed):
        print("停止: 足場確認（--foothold-device と --foothold-confirmed）が必要です。認証情報は渡さないでください。")
        return 2
    if a.cmd=="candidates":
        for i,r in enumerate(candidates(keyword=a.keyword),1):
            print(f"{i}. {r['date']} {r['from']}〜{r['to']} {r['title']}")
    elif a.cmd=="reserve":
        if not a.title: print("停止: --title が必要です"); return 2
        reserve(a.title)
    elif a.cmd=="download":
        download(); play_page()
    elif a.cmd=="play":
        play_page()
    else:
        print(f"rfriends3: {RF} / 録音{len(recordings())}件 / lighttpd 127.0.0.1:8000")
    return 0

if __name__=="__main__":
    sys.exit(main())
