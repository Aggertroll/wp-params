import zipfile,re,sys,html
z=zipfile.ZipFile(sys.argv[1])
ss=[html.unescape(''.join(re.findall(r'<t[^>]*>(.*?)</t>',si,re.S))) for si in re.findall(r'<si>(.*?)</si>',z.read('xl/sharedStrings.xml').decode(),re.S)]
wb=z.read('xl/workbook.xml').decode()
names=re.findall(r'<sheet [^>]*name="([^"]*)"',wb)
def col(r):
    s=re.match(r'[A-Z]+',r).group();n=0
    for c in s:n=n*26+ord(c)-64
    return n-1
def sheet(i):
    x=z.read(f'xl/worksheets/sheet{i}.xml').decode();rows=[]
    for rw in re.findall(r'<row [^>]*>(.*?)</row>',x,re.S):
        d={}
        for m in re.finditer(r'<c r="([A-Z]+\d+)"([^>]*?)(?:/>|>(.*?)</c>)',rw,re.S):
            v=re.search(r'<v>(.*?)</v>',m.group(3) or '')
            if not v: continue
            v=v.group(1)
            if 't="s"' in m.group(2): v=ss[int(v)]
            d[col(m.group(1))]=v
        rows.append(d)
    return rows
if __name__=="__main__":
    n=int(sys.argv[2]);k=int(sys.argv[3])
    print(names)
    for i in range(1,len(names)+1):
        r=sheet(i);print('\n##',i,names[i-1],len(r),'rows')
        for d in r[:k]: print({a:b[:40] for a,b in d.items()})
