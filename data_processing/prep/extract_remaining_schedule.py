"""Extract schedule cells from downloaded KBO attachments; no source text redistribution."""
from pathlib import Path
import struct, zipfile, xml.etree.ElementTree as ET, json, hashlib
BASE=Path(__file__).resolve().parent
DOWNLOADS=Path.home()/"Downloads"
SOURCES=[
("remaining_2023",2023,"2023-08-29","8800","2023 KBO 정규시즌 잔여경기 재편성 일정.doc"),
("remaining_2024",2024,"2024-08-17","10175","2024 KBO 정규시즌 잔여 경기 재편성 일정.docx"),
("remaining2_2024",2024,"2024-09-24","10212","2024 신한 SOL뱅크 KBO 정규시즌 2차 잔여 경기 일정 확정.docx"),
("remaining_2025",2025,"2025-08-19","11647","별첨.2025 신한 SOL 뱅크 KBO 리그 정규시즌 잔여 경기 일정.docx"),
("remaining2_2025",2025,"2025-09-26","11688","2025 신한 SOL뱅크 KBO 정규시즌 2차 잔여 경기 일정.docx"),
("remaining2_2023",2023,"2023-10-06","9837","2023 신한은행 SOL KBO 리그 취소 경기 재편성 확정.docx"),
]
NS={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
def docx_rows(path):
    root=ET.fromstring(zipfile.ZipFile(path).read("word/document.xml"))
    return [["".join(t.text or "" for t in c.findall(".//w:t",NS)).strip()
             for c in row.findall("w:tc",NS)] for row in root.findall(".//w:tr",NS)]
def cfb_stream(path, name):
    b=path.read_bytes()
    assert b[:8]==bytes.fromhex("D0CF11E0A1B11AE1")
    ss=1<<struct.unpack_from("<H",b,30)[0]
    def sector(n): return b[(n+1)*ss:(n+2)*ss]
    fatids=[n for n in struct.unpack_from("<109I",b,76) if n<0xfffffffa]
    assert struct.unpack_from("<I",b,72)[0]==0,"Unexpected DIFAT extension"
    fat=[]
    for n in fatids: fat.extend(struct.unpack("<"+"I"*(ss//4),sector(n)))
    def chain(n):
        chunks=[]; seen=set()
        while n<0xfffffffa:
            assert n not in seen; seen.add(n)
            chunks.append(sector(n)); n=fat[n]
        return b"".join(chunks)
    directory=chain(struct.unpack_from("<I",b,48)[0])
    for i in range(0,len(directory),128):
        e=directory[i:i+128]; length=struct.unpack_from("<H",e,64)[0]
        nm=e[:max(0,length-2)].decode("utf-16le",errors="ignore")
        if nm==name:
            size=struct.unpack_from("<Q",e,120)[0]
            assert size>=4096
            return chain(struct.unpack_from("<I",e,116)[0])[:size]
    raise ValueError(name)
def doc_rows(path):
    stream=cfb_stream(path,"WordDocument")
    # MS-DOC 2.4.1: the piece table, not the physical sector order, defines text.
    table_stream=cfb_stream(path,"1Table")
    fc,lcb=struct.unpack_from("<II",stream,0x1a2)
    clx=table_stream[fc:fc+lcb]
    assert clx[0]==2
    size=struct.unpack_from("<I",clx,1)[0]
    plc=clx[5:5+size]; n=(size-4)//12
    cps=struct.unpack_from("<"+"I"*(n+1),plc)
    chunks=[]
    for i in range(n):
        raw_fc=struct.unpack_from("<I",plc,4*(n+1)+8*i+2)[0]
        compressed=bool(raw_fc&0x40000000)
        offset=raw_fc&0x3fffffff; chars=cps[i+1]-cps[i]
        if compressed:
            offset//=2; chunks.append(stream[offset:offset+chars].decode("cp1252"))
        else:
            chunks.append(stream[offset:offset+2*chars].decode("utf-16le"))
    text="".join(chunks)
    assert text.count("2023 KBO")>=1 and "\x07" in text
    # Each Word table row has twelve cell marks and one end-of-row mark.
    table=text[text.index("월\x07일\x07요일\x07잠실"):]
    cells=table.split("\x07")
    rows=[]
    for start in range(0,len(cells)-12,13):
        assert cells[start+12]=="", "Word row boundary mismatch"
        rows.append(cells[start:start+12])
    return rows
def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-dir",type=Path,default=DOWNLOADS)
    source_dir=parser.parse_args().source_dir
    records=[]; audits=[]
    for key,year,pub,notice,name in SOURCES:
        path=source_dir/name
        rows=doc_rows(path) if path.suffix==".doc" else docx_rows(path)
        month=None; count=0; dates=[]
        for index,c in enumerate(rows):
            if len(c)<12: continue
            if c[:4]==["월","일","요일","잠실"]: continue
            if c[0].strip(): month=int(c[0])
            day=int(c[1]); date=f"{year}-{month:02}-{day:02}"
            import datetime
            assert datetime.date.fromisoformat(date).weekday()==["월","화","수","목","금","토","일"].index(c[2])
            cell=c[3].strip()
            reserve="(" in cell and "(DH)" not in cell
            games=0 if not cell or reserve else 2 if "(DH)" in cell else 1
            records.append(dict(source_id=key,date=date,jamsil_cell=cell,games=games,
                reserve_only=int(reserve),publication_date=pub,
                conservative_available_at_kst=pub+"T00:00", # replaced below by next day
                evidence_url="https://www.koreabaseball.com/MediaNews/Notice/View.aspx?bdSe="+notice,
                source_row_index=index))
            records[-1]["conservative_available_at_kst"]=(datetime.date.fromisoformat(pub)+datetime.timedelta(days=1)).isoformat()+" 00:00"
            count+=games; dates.append(date)
        audits.append(dict(source_id=key,filename=name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            extracted_days=len(dates),first_date=min(dates),last_date=max(dates),scheduled_jamsil_games=count))
    import csv
    dest=BASE/"sources"/"remaining_schedule_cells.csv"
    with dest.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(records[0])); w.writeheader(); w.writerows(records)
    (BASE/"sources"/"remaining_extraction_audit.json").write_text(json.dumps(audits,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(audits,ensure_ascii=False,indent=2))
if __name__=="__main__":main()

