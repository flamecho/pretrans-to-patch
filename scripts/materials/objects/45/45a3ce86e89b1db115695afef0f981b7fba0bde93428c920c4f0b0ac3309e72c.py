raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
s = open(_ptp_config.value('input_5251a6a5fb'), encoding='utf-8').read()
old = "chars=sorted([c for c in uni if c!='\\n'])\nchidx={c:i for i,c in enumerate(chars)}\nV=len(chars); DIM=V+1\nassert '＄' in chidx, 'need fullwidth dollar in LM'"
if old in s:
    new = "chars=sorted([c for c in uni if c!='\\n'])\nchars.append('＄')\nuni['＄']=25000\nchidx={c:i for i,c in enumerate(chars)}\nV=len(chars); DIM=V+1"
    s = s.replace(old, new)
    print('patch A applied')
old2 = 'LP[:]=np.maximum(LP,FLOOR)\nii=[];jj=[];nn=[]'
new2 = "# placeholder char: self-bigram favored, backoff elsewhere\np=chidx['＄']\nLP[p,p]=0.5\nfor j,c in enumerate(chars):\n    u=math.log((uni[c]+0.5)/(tot+25000+0.5*V))\n    LP[p,j]=max(LP[p,j],u-4.0)\n    LP[j,p]=max(LP[j,p],u-4.0)\nLP[p,DIM-1]=FLOOR; LP[DIM-1,p]=FLOOR\nLP[:]=np.maximum(LP,FLOOR)\nLP[p,p]=0.5\nii=[];jj=[];nn=[]"
assert old2 in s, 'old2 missing'
s = s.replace(old2, new2)
print('patch B applied')
open(_ptp_config.value('input_5251a6a5fb'), 'w', encoding='utf-8').write(s)
