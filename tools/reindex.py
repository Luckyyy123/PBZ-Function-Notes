"""在仓库根目录运行 python tools/reindex.py，同步离线检索页。需要 Python 3.9 或更新版本。"""
from pathlib import Path
import gzip,base64,json,sys

root=Path(__file__).resolve().parents[1]
target=root/"index.html"
order="函数 原生接口 直接调用 指令定位 蓝图 脚本分派 数据结构 字段 地图字段 全局 实例关系 子系统 类缓存 关键类 虚表目录 主虚表槽 次级虚表槽 原生虚表槽 地图虚表分派".split()
def pack():
    names={p.stem for p in (root/"data").glob("*.tsv")}
    if set(order)!=names:
        raise ValueError(f"目录和文件名不一致 {names ^ set(order)}")
    data={}
    for name in order:
        text=(root/"data"/(name+".tsv")).read_text(encoding="utf-8-sig").strip("\n")
        lines=text.split("\n")
        width=lines[0].count("\t")
        if width<1 or any(line.count("\t")!=width for line in lines):
            raise ValueError(f"{name} 存在错列")
        payload=gzip.compress(text.encode(),compresslevel=6,mtime=0)
        data[name]=[len(lines)-1,base64.b64encode(payload).decode()]
    return data

if __name__=="__main__":
    text=target.read_text(encoding="utf8")
    a=text.index('id="tables">')+len('id="tables">')
    b=text.index("</script>",a)
    data=pack()
    if "--check" in sys.argv:
        saved=json.loads(text[a:b])
        assert saved.keys()==data.keys()
        for k,(n,x) in data.items():
            if saved[k][0]!=n or gzip.decompress(base64.b64decode(x))!=gzip.decompress(base64.b64decode(saved[k][1])):
                raise ValueError(f"检索页与 {k} 不一致")
    else:
        target.write_bytes((text[:a]+json.dumps(data,ensure_ascii=False,separators=(",",":"))+text[b:]).encode())
    print(len(data),"张表",sum(x[0] for x in data.values()),"条记录")
