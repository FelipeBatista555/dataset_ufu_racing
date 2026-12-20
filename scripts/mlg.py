import struct
SIZES = {0:1,1:1,2:2,3:2,4:4,5:4,6:8,7:4,10:1,11:2,12:4,16:1,17:2,18:4}
FMT = {0:'B',1:'b',2:'H',3:'h',4:'I',5:'i',6:'q',7:'f',10:'B',11:'H',12:'I',16:'B',17:'H',18:'I'}
def parse(path):
    d = open(path,'rb').read()
    assert d[:5]==b'MLVLG'
    ver, ts, info_start, data_start, rec_len, nfields = struct.unpack('>HIIIHH', d[6:24])
    fields=[]; off=24
    for i in range(nfields):
        t = d[off]; name=d[off+1:off+35].split(b'\0')[0].decode('latin1'); units=d[off+35:off+45].split(b'\0')[0].decode('latin1')
        style=d[off+45]; scale,transform=struct.unpack('>ff', d[off+46:off+54]); digits=struct.unpack('b',d[off+54:off+55])[0]
        cat=d[off+55:off+89].split(b'\0')[0].decode('latin1')
        fields.append(dict(type=t,name=name,units=units,scale=scale,transform=transform,digits=digits,cat=cat)); off+=89
    total = sum(SIZES[f['type']] for f in fields)
    rowfmt = '>' + ''.join(FMT[f['type']] for f in fields)
    rows=[]; markers=[]; p=data_start
    while p < len(d):
        bt = d[p]
        if bt==0:
            if p+4+rec_len+1 > len(d): break
            vals = struct.unpack(rowfmt, d[p+4:p+4+rec_len])
            rows.append([ (v+f['transform'])*f['scale'] if f['type'] < 10 else v for v,f in zip(vals,fields)])
            p += 4+rec_len+1
        elif bt==1:
            msg=d[p+4:p+54].split(b'\0')[0].decode('latin1'); markers.append((len(rows),msg)); p+=54
        else:
            break
    return dict(version=ver, timestamp=ts, rec_len=rec_len, fields=fields, sum_sizes=total, rows=rows, markers=markers)
