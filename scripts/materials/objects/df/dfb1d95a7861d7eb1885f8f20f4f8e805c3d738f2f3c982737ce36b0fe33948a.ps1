param(
  [string]$InstallBin = '${PTP_INPUT_9688D2722C}',
  [string]$RootJson = '${PTP_INPUT_875EE363B1}',
  [string]$OutDir = '${PTP_INPUT_3ACB9D1FB4}',
  [string]$Eboot = '${PTP_INPUT_053A5FABA2}',
  [string]$MetaOut = '${PTP_INPUT_4F715B3F26}',
  [string]$RoundTripPlain = '${PTP_INPUT_DD7309E1DF}',
  [string]$RoundTripOut = '${PTP_INPUT_27FCAE707A}',
  [switch]$EncryptRoundTrip,
  [switch]$MetaOnly
)
$ErrorActionPreference = 'Stop'
$cs = @'
using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
public static class MiyakoPgdReader {
    static readonly byte[] K38={0x12,0x46,0x8D,0x7E,0x1C,0x42,0x20,0x9B,0xBA,0x54,0x26,0x83,0x5E,0xB0,0x33,0x03};
    static readonly byte[] K39={0xC4,0x3B,0xB6,0xD6,0x53,0xEE,0x67,0x49,0x3E,0xA9,0x5F,0xBC,0x0C,0xED,0x6F,0x8A};
    static readonly byte[] K63={0x9C,0x9B,0x13,0x72,0xF8,0xC6,0x40,0xCF,0x1C,0x62,0xF5,0xD5,0x92,0xDD,0xB5,0x82};
    static readonly byte[] K1A90={0xED,0xE2,0x5D,0x2D,0xBB,0xF8,0x12,0xE5,0x3C,0x5C,0x59,0x32,0xFA,0xE3,0xE2,0x43};
    static readonly byte[] L1CD4={0xE3,0x50,0xED,0x1D,0x91,0x0A,0x1F,0xD0,0x29,0xBB,0x1C,0x3E,0xF3,0x40,0x77,0xFB};
    static readonly byte[] L1CE4={0x13,0x5F,0xA4,0x7C,0xAB,0x39,0x5B,0xA4,0x76,0xB8,0xCC,0xA9,0x8F,0x3A,0x04,0x45};
    static readonly byte[] L1CF4={0x67,0x8D,0x7F,0xA3,0x2A,0x9C,0xA0,0xD1,0x50,0x8A,0xD8,0x38,0x5E,0x4B,0x01,0x7E};
    static readonly byte[] Z16=new byte[16];
    static byte[] Xor(byte[] a, byte[] b) { byte[] o=new byte[a.Length]; for(int i=0;i<a.Length;i++) o[i]=(byte)(a[i]^b[i]); return o; }
    static byte[] Slice(byte[] d,int o,int n) { byte[] x=new byte[n]; Buffer.BlockCopy(d,o,x,0,n); return x; }
    static byte[] Aes(byte[] key, byte[] data, bool encrypt, bool cbc) {
        using (var a=System.Security.Cryptography.Aes.Create()) {
            a.Key=key; a.Mode=cbc?CipherMode.CBC:CipherMode.ECB; a.Padding=PaddingMode.None; a.IV=new byte[16];
            using(ICryptoTransform t=encrypt?a.CreateEncryptor():a.CreateDecryptor()) return t.TransformFinalBlock(data,0,data.Length);
        }
    }
    static byte[] Shift(byte[] x) {
        byte[] o=new byte[16]; int carry=(x[0]&0x80)!=0?0x87:0;
        for(int i=0;i<15;i++) o[i]=(byte)(((x[i]<<1)|(x[i+1]>>7))&0xff);
        o[15]=(byte)(((x[15]<<1)^carry)&0xff); return o;
    }
    static byte[] Mac(byte[] data, byte[] vkey) {
        byte[] l=Aes(K38,Z16,true,false), k1=Shift(l), k2=Shift(k1);
        bool complete=data.Length>0 && data.Length%16==0;
        int n=Math.Max(1,(data.Length+15)/16); byte[] prev=Z16;
        for(int i=0;i<n-1;i++) { byte[] b=Slice(data,i*16,16); prev=Aes(K38,Xor(b,prev),true,false); }
        byte[] last=new byte[16]; int rem=data.Length-(n-1)*16;
        if(rem>0) Buffer.BlockCopy(data,(n-1)*16,last,0,rem);
        if(complete) last=Xor(last,k1); else { last[rem]=0x80; last=Xor(last,k2); }
        byte[] mac=Xor(Aes(K38,Xor(last,prev),true,false),L1CD4);
        return vkey==null?mac:Aes(K38,Xor(mac,vkey),true,false);
    }
    static byte[] Stream(byte[] keymat,long off,int size) {
        if(off%16!=0 || size%16!=0) throw new ArgumentException("unaligned stream request");
        byte[] nonce=Xor(Aes(K39,Xor(keymat,L1CF4),false,true),L1CE4); int n=size/16; byte[] ctr=new byte[size];
        for(int i=0;i<n;i++) { Buffer.BlockCopy(nonce,0,ctr,i*16,12); uint c=checked((uint)(1+off/16+i)); Buffer.BlockCopy(BitConverter.GetBytes(c),0,ctr,i*16+12,4); }
        byte[] ks=Aes(K63,ctr,false,true);
        if(off!=0) { byte[] prior=new byte[16]; Buffer.BlockCopy(nonce,0,prior,0,12); Buffer.BlockCopy(BitConverter.GetBytes(checked((uint)(off/16))),0,prior,12,4); for(int i=0;i<16;i++) ks[i]^=prior[i]; }
        return ks;
    }
    public static Dictionary<string,object> Header(string path) {
        byte[] h=new byte[0x90]; using(var f=File.OpenRead(path)) { if(f.Read(h,0,h.Length)!=h.Length) throw new EndOfStreamException(); }
        if(h[0]!=0 || h[1]!=0x50 || h[2]!=0x47 || h[3]!=0x44) throw new InvalidDataException("PGD signature mismatch");
        byte[] protectedMac=Slice(h,0x70,16); bool mac80=Equal(Mac(Slice(h,0,0x80),K1A90),Slice(h,0x80,16));
        byte[] vkey=Xor(Mac(Slice(h,0,0x70),null),Aes(K38,protectedMac,false,true));
        byte[] ckey=Xor(Slice(h,0x10,16),vkey); byte[] desc=Xor(Slice(h,0x30,0x60),Stream(ckey,0,0x60));
        int fileSize=BitConverter.ToInt32(desc,0x14), blockSize=BitConverter.ToInt32(desc,0x18), dataOffset=BitConverter.ToInt32(desc,0x1c);
        long aligned=((long)fileSize+15)&~15L;
        long blocks=(aligned+blockSize-1)&~((long)blockSize-1);
        blocks/=blockSize;
        long tableOffset=dataOffset+aligned;
        long requiredSize=tableOffset+blocks*16;
        long actualSize=new FileInfo(path).Length;
        return new Dictionary<string,object>{
            {"mac80",mac80},{"key_index",BitConverter.ToUInt32(h,4)},
            {"drm_type",BitConverter.ToUInt32(h,8)},{"file_size",fileSize},
            {"block_size",blockSize},{"data_offset",dataOffset},
            {"aligned_data_size",aligned},{"table_offset",tableOffset},
            {"table_blocks",blocks},{"required_pgd_size",requiredSize},
            {"actual_file_size",actualSize},{"pgd_size_exact",requiredSize==actualSize},
            {"dkey",Slice(desc,0,16)},{"vkey",vkey}
        };
    }
    static bool Equal(byte[] a,byte[] b) { if(a.Length!=b.Length)return false; int z=0; for(int i=0;i<a.Length;i++)z|=a[i]^b[i]; return z==0; }
    public static byte[] DecryptRange(string path,long off,int size,Dictionary<string,object> h) {
        long pad=off%16,b0=off-pad; int need=checked((int)(((size+pad+15)/16)*16));
        byte[] keymat=Xor((byte[])h["dkey"],(byte[])h["vkey"]); byte[] ks=Stream(keymat,b0,need); byte[] enc=new byte[size];
        using(var f=File.OpenRead(path)) { f.Position=0x90+off; int got=0; while(got<size) { int r=f.Read(enc,got,size-got); if(r==0)throw new EndOfStreamException(); got+=r; } }
        byte[] result=new byte[size]; for(int i=0;i<size;i++) result[i]=(byte)(enc[i]^ks[(int)pad+i]); return result;
    }
    public static void EncryptPlaintextForRoundTrip(string pgdPath,string plainPath,string outPath) {
        var h=Header(pgdPath);
        long dataSize=Convert.ToInt64(h["file_size"]);
        if(new FileInfo(plainPath).Length!=dataSize) throw new InvalidDataException("Plaintext length differs from PGD data_size");
        byte[] keymat=Xor((byte[])h["dkey"],(byte[])h["vkey"]);
        const int chunkSize=4*1024*1024;
        byte[] buf=new byte[chunkSize];
        using(var original=File.OpenRead(pgdPath))
        using(var output=File.Create(outPath)) {
            original.CopyTo(output,chunkSize);
            using(var plain=File.OpenRead(plainPath)) {
                long offset=0;
                while(offset<dataSize) {
                    int count=(int)Math.Min(chunkSize,dataSize-offset);
                    int got=0;
                    while(got<count) { int r=plain.Read(buf,got,count-got); if(r==0)throw new EndOfStreamException(); got+=r; }
                    byte[] ks=Stream(keymat,offset,count);
                    for(int i=0;i<count;i++) buf[i]^=ks[i];
                    output.Position=0x90+offset;
                    output.Write(buf,0,count);
                    offset+=count;
                }
            }
            output.Flush(true);
        }
    }
}
'@
Add-Type -TypeDefinition $cs -Language CSharp
if($EncryptRoundTrip) {
  [MiyakoPgdReader]::EncryptPlaintextForRoundTrip($InstallBin,$RoundTripPlain,$RoundTripOut)
  Get-Item -LiteralPath $RoundTripOut | Select-Object FullName,Length
  return
}
$header=[MiyakoPgdReader]::Header($InstallBin)
if(-not $header['mac80']) { throw 'PGD MAC validation failed; no resource written.' }
$meta=[ordered]@{}
foreach($key in @('mac80','key_index','drm_type','file_size','block_size','data_offset','aligned_data_size','table_offset','table_blocks','required_pgd_size','actual_file_size','pgd_size_exact')) {
  $meta[$key]=$header[$key]
}
$meta | ConvertTo-Json | Set-Content -LiteralPath $MetaOut -Encoding utf8
if($MetaOnly) { return }
$root=Get-Content -LiteralPath $RootJson -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable
foreach($name in @('motion_body.bin','motion_info.psb.m')) {
  $record=$root[$name]; $size=[int]$record[1]; $offset=[long]$record[2]
  $bytes=[MiyakoPgdReader]::DecryptRange($InstallBin,$offset,$size,$header)
  [System.IO.File]::WriteAllBytes((Join-Path $OutDir $name),$bytes)
  [pscustomobject]@{Member=$name;Bytes=$size;PGD_MAC=$header['mac80']}
}
