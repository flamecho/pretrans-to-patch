param([string]$TaskWork)
$ErrorActionPreference='Stop'
Add-Type -Path '${PTP_INPUT_D98CF83DD9}'
$paths=@{
    original=(Join-Path $TaskWork 'original\Media\Managed\Assembly-CSharp.dll')
    patched=(Join-Path $TaskWork 'accepted-v022\app\PCSG01048\Media\Managed\Assembly-CSharp.dll')
    sony=(Join-Path $TaskWork 'original\Media\Managed\SonyVitaSavedGames.dll')
}
foreach($key in $paths.Keys){
    $mod=[dnlib.DotNet.ModuleDefMD]::Load($paths[$key])
    try{
        $types=foreach($typ in $mod.GetTypes()){
            $selected=($key -eq 'sony') -or ($typ.FullName -match 'Save|Serialize|HistoryManager|mvUnityCapture|Sqt\.tips|IO\.DataBase|Variable\.(Preference|.*Variable)|SQLite\.')
            if(-not $selected){continue}
            $methods=foreach($m in $typ.Methods){
                $ins=if($m.HasBody){@($m.Body.Instructions | ForEach-Object {
                    [pscustomobject]@{offset=$_.Offset;op=$_.OpCode.Name;operand=if($null -eq $_.Operand){$null}else{$_.Operand.ToString()}}
                })}else{@()}
                [pscustomobject]@{name=$m.Name.String;token=$m.MDToken.Raw;signature=$m.FullName;instructions=$ins;pinvoke=if($m.HasImplMap){$m.ImplMap.Name.String}else{$null}}
            }
            $fields=@($typ.Fields | ForEach-Object {[pscustomobject]@{signature=$_.FullName;token=$_.MDToken.Raw;constant=if($_.HasConstant){$_.Constant.Value}else{$null};marshal=if($null -ne $_.MarshalType){$_.MarshalType.ToString()}else{$null}}})
            [pscustomobject]@{type=$typ.FullName;token=$typ.MDToken.Raw;fields=$fields;methods=$methods;attributes=$typ.Attributes.ToString();layout=if($typ.HasClassLayout){$typ.ClassLayout.ToString()}else{$null}}
        }
        [pscustomobject]@{mvid=$mod.Mvid.ToString();types=@($types)} | ConvertTo-Json -Depth 20 -Compress | Set-Content -LiteralPath (Join-Path $TaskWork ($key+'-save-il.json')) -Encoding UTF8
        Write-Output ($key+': '+@($types).Count+' types')
    }finally{$mod.Dispose()}
}
