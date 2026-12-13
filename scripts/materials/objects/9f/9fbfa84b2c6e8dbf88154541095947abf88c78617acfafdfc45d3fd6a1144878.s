.section .text.u0,"ax"
.Lu0:
beasts_text_entry:
cbnz x0, .Lskip0
b text_original
.Lskip0:
b .Lu1
.section .text.u1,"ax"
.Lu1:
cbnz x1, .Lskip1
b text_original
.Lskip1:
b .Lu2
.section .text.u2,"ax"
.Lu2:
ldr w8, [x0, #0x20]
b .Lu3
.section .text.u3,"ax"
.Lu3:
tbnz w8, #31, .Lskip3
b text_flags_ready
.Lskip3:
b .Lu4
.section .text.u4,"ax"
.Lu4:
and w8, w8, #0xffff
b .Lu5
.section .text.u5,"ax"
.Lu5:
str w8, [x0, #0x20]
b .Lu6
.section .text.u6,"ax"
.Lu6:
text_flags_ready:
mov x9, x1
b .Lu7
.section .text.u7,"ax"
.Lu7:
add x10, x1, #2047
b .Lu8
.section .text.u8,"ax"
.Lu8:
adrp x11, body_return
b .Lu9
.section .text.u9,"ax"
.Lu9:
add x11, x11, :lo12:body_return
b .Lu10
.section .text.u10,"ax"
.Lu10:
mov w14, #896
b .Lu11
.section .text.u11,"ax"
.Lu11:
cmp x30, x11
b .Lu12
.section .text.u12,"ax"
.Lu12:
b.eq .Lskip12
b text_scan
.Lskip12:
b .Lu13
.section .text.u13,"ax"
.Lu13:
ldrsh w12, [x19, #0x940]
b .Lu14
.section .text.u14,"ax"
.Lu14:
ldr w11, [x19]
b .Lu15
.section .text.u15,"ax"
.Lu15:
cmp w11, #6
b .Lu16
.section .text.u16,"ax"
.Lu16:
sub w13, w12, #14
b .Lu17
.section .text.u17,"ax"
.Lu17:
csel w12, w13, w12, eq
b .Lu18
.section .text.u18,"ax"
.Lu18:
cmp w12, #0
b .Lu19
.section .text.u19,"ax"
.Lu19:
csel w12, w12, wzr, gt
b .Lu20
.section .text.u20,"ax"
.Lu20:
sub w14, w14, w12
b .Lu21
.section .text.u21,"ax"
.Lu21:
text_scan:
ldrb w11, [x9]
b .Lu22
.section .text.u22,"ax"
.Lu22:
cbnz w11, .Lskip22
b text_original
.Lskip22:
b .Lu23
.section .text.u23,"ax"
.Lu23:
cmp w11, #0x7e
b .Lu24
.section .text.u24,"ax"
.Lu24:
b.eq .Lskip24
b text_scan_next
.Lskip24:
b .Lu25
.section .text.u25,"ax"
.Lu25:
ldrb w11, [x9, #1]
b .Lu26
.section .text.u26,"ax"
.Lu26:
cmp w11, #0x42
b .Lu27
.section .text.u27,"ax"
.Lu27:
b.eq .Lskip27
b text_scan_next
.Lskip27:
b .Lu28
.section .text.u28,"ax"
.Lu28:
ldrb w11, [x9, #2]
b .Lu29
.section .text.u29,"ax"
.Lu29:
cmp w11, #0x50
b .Lu30
.section .text.u30,"ax"
.Lu30:
b.ne .Lskip30
b text_scan_end
.Lskip30:
b .Lu31
.section .text.u31,"ax"
.Lu31:
cmp w11, #0x43
b .Lu32
.section .text.u32,"ax"
.Lu32:
b.eq .Lskip32
b text_scan_next
.Lskip32:
b .Lu33
.section .text.u33,"ax"
.Lu33:
text_scan_end:
ldrb w11, [x9, #3]
b .Lu34
.section .text.u34,"ax"
.Lu34:
cmp w11, #0x7e
b .Lu35
.section .text.u35,"ax"
.Lu35:
b.ne .Lskip35
b text_marked
.Lskip35:
b .Lu36
.section .text.u36,"ax"
.Lu36:
text_scan_next:
add x9, x9, #1
b .Lu37
.section .text.u37,"ax"
.Lu37:
cmp x9, x10
b .Lu38
.section .text.u38,"ax"
.Lu38:
b.hs .Lskip38
b text_scan
.Lskip38:
b .Lu39
.section .text.u39,"ax"
.Lu39:
text_original:
sub sp, sp, #0x100
b .Lu40
.section .text.u40,"ax"
.Lu40:
b native_text_set_continue
.section .text.u41,"ax"
.Lu41:
text_marked:
ldr w12, [x0, #0x30]
b .Lu42
.section .text.u42,"ax"
.Lu42:
ldr w13, [x0, #0x2c]
b .Lu43
.section .text.u43,"ax"
.Lu43:
cmp w13, #1
b .Lu44
.section .text.u44,"ax"
.Lu44:
b.ne .Lskip44
b text_fixed_advance
.Lskip44:
b .Lu45
.section .text.u45,"ax"
.Lu45:
mov w15, #2
b .Lu46
.section .text.u46,"ax"
.Lu46:
cmp w12, w15
b .Lu47
.section .text.u47,"ax"
.Lu47:
csel w15, w12, w15, gt
b .Lu48
.section .text.u48,"ax"
.Lu48:
add w15, w15, #48
b .Lu49
.section .text.u49,"ax"
.Lu49:
add w12, w12, #48
b .Lu50
.section .text.u50,"ax"
.Lu50:
ldr w13, [x0, #0x50]
b .Lu51
.section .text.u51,"ax"
.Lu51:
tbnz w8, #2, .Lskip51
b text_size_ready
.Lskip51:
b .Lu52
.section .text.u52,"ax"
.Lu52:
mov w13, #48
b .Lu53
.section .text.u53,"ax"
.Lu53:
text_size_ready:
add w12, w12, w12, lsl #1
b .Lu54
.section .text.u54,"ax"
.Lu54:
mov w11, #47
b .Lu55
.section .text.u55,"ax"
.Lu55:
madd w15, w15, w13, w11
b .Lu56
.section .text.u56,"ax"
.Lu56:
madd w12, w12, w13, w11
b .Lu57
.section .text.u57,"ax"
.Lu57:
mov w11, #48
b .Lu58
.section .text.u58,"ax"
.Lu58:
sdiv w15, w15, w11
b .Lu59
.section .text.u59,"ax"
.Lu59:
sdiv w12, w12, w11
b .Lu60
.section .text.u60,"ax"
.Lu60:
add w12, w12, w15
b .Lu61
.section .text.u61,"ax"
.Lu61:
b text_reduce
.section .text.u62,"ax"
.Lu62:
text_fixed_advance:
lsl w12, w12, #2
b .Lu63
.section .text.u63,"ax"
.Lu63:
text_reduce:
cmp w12, #0
b .Lu64
.section .text.u64,"ax"
.Lu64:
csel w12, w12, wzr, gt
b .Lu65
.section .text.u65,"ax"
.Lu65:
sub w14, w14, w12
b .Lu66
.section .text.u66,"ax"
.Lu66:
adrp x11, log_return
b .Lu67
.section .text.u67,"ax"
.Lu67:
add x11, x11, :lo12:log_return
b .Lu68
.section .text.u68,"ax"
.Lu68:
cmp x30, x11
b .Lu69
.section .text.u69,"ax"
.Lu69:
b.eq .Lskip69
b text_width_ready
.Lskip69:
b .Lu70
.section .text.u70,"ax"
.Lu70:
ldr w11, [x19, #0x10b0]
b .Lu71
.section .text.u71,"ax"
.Lu71:
tst w11, #0x60
b .Lu72
.section .text.u72,"ax"
.Lu72:
b.eq .Lskip72
b text_width_ready
.Lskip72:
b .Lu73
.section .text.u73,"ax"
.Lu73:
mov w11, #663
b .Lu74
.section .text.u74,"ax"
.Lu74:
cmp w14, w11
b .Lu75
.section .text.u75,"ax"
.Lu75:
csel w14, w14, w11, lo
b .Lu76
.section .text.u76,"ax"
.Lu76:
text_width_ready:
cmp w14, #64
b .Lu77
.section .text.u77,"ax"
.Lu77:
mov w11, #64
b .Lu78
.section .text.u78,"ax"
.Lu78:
csel w14, w14, w11, gt
b .Lu79
.section .text.u79,"ax"
.Lu79:
orr w8, w8, w14, lsl #16
b .Lu80
.section .text.u80,"ax"
.Lu80:
orr w8, w8, #0x80000000
b .Lu81
.section .text.u81,"ax"
.Lu81:
str w8, [x0, #0x20]
b .Lu82
.section .text.u82,"ax"
.Lu82:
stp x19, x30, [sp, #-0x20]!
b .Lu83
.section .text.u83,"ax"
.Lu83:
mov x19, x0
b .Lu84
.section .text.u84,"ax"
.Lu84:
sub sp, sp, #0x800
b .Lu85
.section .text.u85,"ax"
.Lu85:
mov x0, sp
b .Lu86
.section .text.u86,"ax"
.Lu86:
bl beasts_normalize
b .Lu87
.section .text.u87,"ax"
.Lu87:
mov x0, x19
b .Lu88
.section .text.u88,"ax"
.Lu88:
mov x1, sp
b .Lu89
.section .text.u89,"ax"
.Lu89:
bl text_original
b .Lu90
.section .text.u90,"ax"
.Lu90:
add sp, sp, #0x800
b .Lu91
.section .text.u91,"ax"
.Lu91:
ldp x19, x30, [sp], #0x20
b .Lu92
.section .text.u92,"ax"
.Lu92:
ret
.section .text.u93,"ax"
.Lu93:
beasts_normalize:
add x8, x0, #2047
b .Lu94
.section .text.u94,"ax"
.Lu94:
normalize_next:
cmp x0, x8
b .Lu95
.section .text.u95,"ax"
.Lu95:
b.lo .Lskip95
b normalize_end
.Lskip95:
b .Lu96
.section .text.u96,"ax"
.Lu96:
ldrb w9, [x1]
b .Lu97
.section .text.u97,"ax"
.Lu97:
cbnz w9, .Lskip97
b normalize_end
.Lskip97:
b .Lu98
.section .text.u98,"ax"
.Lu98:
cmp w9, #0x23
b .Lu99
.section .text.u99,"ax"
.Lu99:
b.eq .Lskip99
b normalize_marker
.Lskip99:
b .Lu100
.section .text.u100,"ax"
.Lu100:
ldrb w10, [x1, #1]
b .Lu101
.section .text.u101,"ax"
.Lu101:
cmp w10, #0x6e
b .Lu102
.section .text.u102,"ax"
.Lu102:
b.eq .Lskip102
b normalize_copy
.Lskip102:
b .Lu103
.section .text.u103,"ax"
.Lu103:
ldrb w10, [x1, #2]
b .Lu104
.section .text.u104,"ax"
.Lu104:
cmp w10, #0x7e
b .Lu105
.section .text.u105,"ax"
.Lu105:
b.eq .Lskip105
b normalize_copy
.Lskip105:
b .Lu106
.section .text.u106,"ax"
.Lu106:
ldrb w10, [x1, #3]
b .Lu107
.section .text.u107,"ax"
.Lu107:
cmp w10, #0x42
b .Lu108
.section .text.u108,"ax"
.Lu108:
b.eq .Lskip108
b normalize_copy
.Lskip108:
b .Lu109
.section .text.u109,"ax"
.Lu109:
ldrb w10, [x1, #4]
b .Lu110
.section .text.u110,"ax"
.Lu110:
cmp w10, #0x43
b .Lu111
.section .text.u111,"ax"
.Lu111:
b.eq .Lskip111
b normalize_copy
.Lskip111:
b .Lu112
.section .text.u112,"ax"
.Lu112:
ldrb w10, [x1, #5]
b .Lu113
.section .text.u113,"ax"
.Lu113:
cmp w10, #0x7e
b .Lu114
.section .text.u114,"ax"
.Lu114:
b.eq .Lskip114
b normalize_copy
.Lskip114:
b .Lu115
.section .text.u115,"ax"
.Lu115:
add x1, x1, #6
b .Lu116
.section .text.u116,"ax"
.Lu116:
b normalize_next
.section .text.u117,"ax"
.Lu117:
normalize_marker:
cmp w9, #0x7e
b .Lu118
.section .text.u118,"ax"
.Lu118:
b.eq .Lskip118
b normalize_copy
.Lskip118:
b .Lu119
.section .text.u119,"ax"
.Lu119:
ldrb w10, [x1, #1]
b .Lu120
.section .text.u120,"ax"
.Lu120:
cmp w10, #0x42
b .Lu121
.section .text.u121,"ax"
.Lu121:
b.eq .Lskip121
b normalize_copy
.Lskip121:
b .Lu122
.section .text.u122,"ax"
.Lu122:
ldrb w10, [x1, #2]
b .Lu123
.section .text.u123,"ax"
.Lu123:
cmp w10, #0x50
b .Lu124
.section .text.u124,"ax"
.Lu124:
b.ne .Lskip124
b normalize_marker_end
.Lskip124:
b .Lu125
.section .text.u125,"ax"
.Lu125:
cmp w10, #0x43
b .Lu126
.section .text.u126,"ax"
.Lu126:
b.eq .Lskip126
b normalize_copy
.Lskip126:
b .Lu127
.section .text.u127,"ax"
.Lu127:
normalize_marker_end:
ldrb w10, [x1, #3]
b .Lu128
.section .text.u128,"ax"
.Lu128:
cmp w10, #0x7e
b .Lu129
.section .text.u129,"ax"
.Lu129:
b.eq .Lskip129
b normalize_copy
.Lskip129:
b .Lu130
.section .text.u130,"ax"
.Lu130:
add x1, x1, #4
b .Lu131
.section .text.u131,"ax"
.Lu131:
b normalize_next
.section .text.u132,"ax"
.Lu132:
normalize_copy:
strb w9, [x0], #1
b .Lu133
.section .text.u133,"ax"
.Lu133:
add x1, x1, #1
b .Lu134
.section .text.u134,"ax"
.Lu134:
b normalize_next
.section .text.u135,"ax"
.Lu135:
normalize_end:
strb wzr, [x0]
b .Lu136
.section .text.u136,"ax"
.Lu136:
ret
.section .text.u137,"ax"
.Lu137:
beasts_place_entry:
str d10, [sp, #-0x50]!
b .Lu138
.section .text.u138,"ax"
.Lu138:
ldr w9, [x0, #0x20]
b .Lu139
.section .text.u139,"ax"
.Lu139:
tbnz w9, #31, .Lskip139
b place_original
.Lskip139:
b .Lu140
.section .text.u140,"ax"
.Lu140:
ldr w10, [x1, #0x78]
b .Lu141
.section .text.u141,"ax"
.Lu141:
cmp w10, #2
b .Lu142
.section .text.u142,"ax"
.Lu142:
b.ls .Lskip142
b place_original
.Lskip142:
b .Lu143
.section .text.u143,"ax"
.Lu143:
ldr w9, [x1, #0x60]
b .Lu144
.section .text.u144,"ax"
.Lu144:
cmp w9, #1
b .Lu145
.section .text.u145,"ax"
.Lu145:
b.ne .Lskip145
b place_tracking_ready
.Lskip145:
b .Lu146
.section .text.u146,"ax"
.Lu146:
ldr w9, [x1, #0x64]
b .Lu147
.section .text.u147,"ax"
.Lu147:
mov w10, #2
b .Lu148
.section .text.u148,"ax"
.Lu148:
cmp w9, w10
b .Lu149
.section .text.u149,"ax"
.Lu149:
csel w9, w9, w10, gt
b .Lu150
.section .text.u150,"ax"
.Lu150:
str w9, [x1, #0x64]
b .Lu151
.section .text.u151,"ax"
.Lu151:
place_tracking_ready:
place_original:
b native_place_continue
.section .text.u152,"ax"
.Lu152:
beasts_punctuation:
adrp x9, ghp_punctuation_table
b .Lu153
.section .text.u153,"ax"
.Lu153:
add x9, x9, :lo12:ghp_punctuation_table
b .Lu154
.section .text.u154,"ax"
.Lu154:
and w10, w1, #0xffffffc0
b .Lu155
.section .text.u155,"ax"
.Lu155:
and w11, w1, #63
b .Lu156
.section .text.u156,"ax"
.Lu156:
mov w12, #PUNCTUATION_GROUPS
b .Lu157
.section .text.u157,"ax"
.Lu157:
punct_loop:
ldr w13, [x9]
b .Lu158
.section .text.u158,"ax"
.Lu158:
cmp w13, w10
b .Lu159
.section .text.u159,"ax"
.Lu159:
b.ne .Lskip159
b punct_found
.Lskip159:
b .Lu160
.section .text.u160,"ax"
.Lu160:
add x9, x9, #24
b .Lu161
.section .text.u161,"ax"
.Lu161:
subs w12, w12, #1
b .Lu162
.section .text.u162,"ax"
.Lu162:
b.eq .Lskip162
b punct_loop
.Lskip162:
b .Lu163
.section .text.u163,"ax"
.Lu163:
mov w0, wzr
b .Lu164
.section .text.u164,"ax"
.Lu164:
ret
.section .text.u165,"ax"
.Lu165:
punct_found:
ldp x13, x14, [x9, #8]
b .Lu166
.section .text.u166,"ax"
.Lu166:
lsrv x13, x13, x11
b .Lu167
.section .text.u167,"ax"
.Lu167:
lsrv x14, x14, x11
b .Lu168
.section .text.u168,"ax"
.Lu168:
and w13, w13, #1
b .Lu169
.section .text.u169,"ax"
.Lu169:
and w14, w14, #1
b .Lu170
.section .text.u170,"ax"
.Lu170:
orr w0, w13, w14, lsl #1
b .Lu171
.section .text.u171,"ax"
.Lu171:
ret
.section .text.u172,"ax"
.Lu172:
beasts_draw_body:
ldr w8, [x0, #0x20]
b .Lu173
.section .text.u173,"ax"
.Lu173:
tbnz w8, #31, .Lskip173
b draw_body_original
.Lskip173:
b .Lu174
.section .text.u174,"ax"
.Lu174:
ldr s16, [x0, #0x74]
b .Lu175
.section .text.u175,"ax"
.Lu175:
ldr s17, [x0, #0x7c]
b .Lu176
.section .text.u176,"ax"
.Lu176:
fmadd s16, s16, s17, s1
b .Lu177
.section .text.u177,"ax"
.Lu177:
mov w8, #0x44060000
b .Lu178
.section .text.u178,"ax"
.Lu178:
fmov s17, w8
b .Lu179
.section .text.u179,"ax"
.Lu179:
fsub s16, s17, s16
b .Lu180
.section .text.u180,"ax"
.Lu180:
fmov s17, #8.0
b .Lu181
.section .text.u181,"ax"
.Lu181:
fminnm s16, s16, s17
b .Lu182
.section .text.u182,"ax"
.Lu182:
fmov s17, #-24.0
b .Lu183
.section .text.u183,"ax"
.Lu183:
fmaxnm s16, s16, s17
b .Lu184
.section .text.u184,"ax"
.Lu184:
fadd s1, s1, s16
b .Lu185
.section .text.u185,"ax"
.Lu185:
draw_body_original:
b native_draw
.section .text.u186,"ax"
.Lu186:
beasts_draw_log:
ldr w8, [x0, #0x20]
b .Lu187
.section .text.u187,"ax"
.Lu187:
tbnz w8, #31, .Lskip187
b draw_log_original
.Lskip187:
b .Lu188
.section .text.u188,"ax"
.Lu188:
ldr w8, [x19, #0x10b4]
b .Lu189
.section .text.u189,"ax"
.Lu189:
tst w8, #0x60
b .Lu190
.section .text.u190,"ax"
.Lu190:
b.eq .Lskip190
b draw_log_original
.Lskip190:
b .Lu191
.section .text.u191,"ax"
.Lu191:
ldr s16, [x0, #0x74]
b .Lu192
.section .text.u192,"ax"
.Lu192:
ldr s17, [x0, #0x7c]
b .Lu193
.section .text.u193,"ax"
.Lu193:
fmul s16, s16, s17
b .Lu194
.section .text.u194,"ax"
.Lu194:
mov w8, #0x42f40000
b .Lu195
.section .text.u195,"ax"
.Lu195:
fmov s17, w8
b .Lu196
.section .text.u196,"ax"
.Lu196:
fsub s16, s17, s16
b .Lu197
.section .text.u197,"ax"
.Lu197:
movi d17, #0
b .Lu198
.section .text.u198,"ax"
.Lu198:
fminnm s16, s16, s17
b .Lu199
.section .text.u199,"ax"
.Lu199:
fmov s17, #-20.0
b .Lu200
.section .text.u200,"ax"
.Lu200:
fmaxnm s16, s16, s17
b .Lu201
.section .text.u201,"ax"
.Lu201:
fadd s1, s1, s16
b .Lu202
.section .text.u202,"ax"
.Lu202:
draw_log_original:
b native_draw
.section .text.u203,"ax"
.Lu203:
beasts_body_anchor:
ldr w8, [x19, #0x944]
b .Lu204
.section .text.u204,"ax"
.Lu204:
ldr x11, [x19, #8]
b .Lu205
.section .text.u205,"ax"
.Lu205:
cbnz x11, .Lskip205
b body_anchor_return
.Lskip205:
b .Lu206
.section .text.u206,"ax"
.Lu206:
ldr w11, [x11, #0x20]
b .Lu207
.section .text.u207,"ax"
.Lu207:
tbnz w11, #31, .Lskip207
b body_anchor_return
.Lskip207:
b .Lu208
.section .text.u208,"ax"
.Lu208:
mov w8, #2
b .Lu209
.section .text.u209,"ax"
.Lu209:
body_anchor_return:
b native_body_anchor_continue
.section .text.u210,"ax"
.Lu210:
beasts_center_name:
mov x9, x20
b .Lu211
.section .text.u211,"ax"
.Lu211:
fmov s2, s9
b .Lu212
.section .text.u212,"ax"
.Lu212:
b center_name
.section .text.u213,"ax"
.Lu213:
beasts_center_name_transition:
mov x9, x19
b .Lu214
.section .text.u214,"ax"
.Lu214:
fmov s2, s8
b .Lu215
.section .text.u215,"ax"
.Lu215:
center_name:
cbnz x0, .Lskip215
b center_name_store
.Lskip215:
b .Lu216
.section .text.u216,"ax"
.Lu216:
ldr w8, [x0, #0x10]
b .Lu217
.section .text.u217,"ax"
.Lu217:
cbnz w8, .Lskip217
b center_name_store
.Lskip217:
b .Lu218
.section .text.u218,"ax"
.Lu218:
stp x0, x30, [sp, #-0x50]!
b .Lu219
.section .text.u219,"ax"
.Lu219:
stp x9, x1, [sp, #0x10]
b .Lu220
.section .text.u220,"ax"
.Lu220:
str x2, [sp, #0x20]
b .Lu221
.section .text.u221,"ax"
.Lu221:
stp s0, s1, [sp, #0x28]
b .Lu222
.section .text.u222,"ax"
.Lu222:
str s2, [sp, #0x30]
b .Lu223
.section .text.u223,"ax"
.Lu223:
add x0, x9, #0x48
b .Lu224
.section .text.u224,"ax"
.Lu224:
bl native_strlen
b .Lu225
.section .text.u225,"ax"
.Lu225:
mov w9, #3
b .Lu226
.section .text.u226,"ax"
.Lu226:
udiv w8, w0, w9
b .Lu227
.section .text.u227,"ax"
.Lu227:
subs w8, w8, #7
b .Lu228
.section .text.u228,"ax"
.Lu228:
csel w8, w8, wzr, gt
b .Lu229
.section .text.u229,"ax"
.Lu229:
ldr x9, [sp, #0x10]
b .Lu230
.section .text.u230,"ax"
.Lu230:
ldrsh w10, [x9, #0x860]
b .Lu231
.section .text.u231,"ax"
.Lu231:
ldr w11, [x9, #0x85c]
b .Lu232
.section .text.u232,"ax"
.Lu232:
add w9, w10, w11
b .Lu233
.section .text.u233,"ax"
.Lu233:
mov w10, #304
b .Lu234
.section .text.u234,"ax"
.Lu234:
madd w8, w8, w9, w10
b .Lu235
.section .text.u235,"ax"
.Lu235:
str w8, [sp, #0x34]
b .Lu236
.section .text.u236,"ax"
.Lu236:
ldr x0, [sp]
b .Lu237
.section .text.u237,"ax"
.Lu237:
add x1, sp, #0x38
b .Lu238
.section .text.u238,"ax"
.Lu238:
add x2, sp, #0x40
b .Lu239
.section .text.u239,"ax"
.Lu239:
bl native_bounds
b .Lu240
.section .text.u240,"ax"
.Lu240:
ldr w8, [sp, #0x34]
b .Lu241
.section .text.u241,"ax"
.Lu241:
sub w9, w8, #80
b .Lu242
.section .text.u242,"ax"
.Lu242:
scvtf s4, w9
b .Lu243
.section .text.u243,"ax"
.Lu243:
ldr s2, [sp, #0x38]
b .Lu244
.section .text.u244,"ax"
.Lu244:
ldr s3, [sp, #0x40]
b .Lu245
.section .text.u245,"ax"
.Lu245:
fsub s5, s3, s2
b .Lu246
.section .text.u246,"ax"
.Lu246:
fcmp s5, s4
b .Lu247
.section .text.u247,"ax"
.Lu247:
b.ls .Lskip247
b center_name_restore_x
.Lskip247:
b .Lu248
.section .text.u248,"ax"
.Lu248:
add w8, w8, #48
b .Lu249
.section .text.u249,"ax"
.Lu249:
scvtf s0, w8
b .Lu250
.section .text.u250,"ax"
.Lu250:
fsub s0, s0, s2
b .Lu251
.section .text.u251,"ax"
.Lu251:
fsub s0, s0, s3
b .Lu252
.section .text.u252,"ax"
.Lu252:
fmov s4, #0.5
b .Lu253
.section .text.u253,"ax"
.Lu253:
ldr s5, [sp, #0x30]
b .Lu254
.section .text.u254,"ax"
.Lu254:
fmadd s0, s0, s4, s5
b .Lu255
.section .text.u255,"ax"
.Lu255:
b center_name_restore
.section .text.u256,"ax"
.Lu256:
center_name_restore_x:
ldr s0, [sp, #0x28]
b .Lu257
.section .text.u257,"ax"
.Lu257:
center_name_restore:
ldp x9, x1, [sp, #0x10]
b .Lu258
.section .text.u258,"ax"
.Lu258:
ldr x2, [sp, #0x20]
b .Lu259
.section .text.u259,"ax"
.Lu259:
ldr s1, [sp, #0x2c]
b .Lu260
.section .text.u260,"ax"
.Lu260:
ldp x0, x30, [sp], #0x50
b .Lu261
.section .text.u261,"ax"
.Lu261:
center_name_store:
str s0, [x9, #0x848]
b .Lu262
.section .text.u262,"ax"
.Lu262:
ret
.equ PUNCTUATION_GROUPS, 5
.global beasts_text_entry
.global beasts_place_entry
.global beasts_body_anchor
.global beasts_draw_body
.global beasts_draw_log
.global beasts_center_name
.global beasts_center_name_transition
.section .rodata.punct,"a"
ghp_punctuation_table:
.byte 0,0,0,0,0,0,0,0,0,0,0,0,2,82,0,140
.byte 0,0,0,0,0,1,0,0,64,0,0,0,0,0,0,0
.byte 0,0,0,32,0,0,0,32,0,0,0,8,0,0,0,8
.byte 128,128,226,0,0,0,0,0,0,0,0,34,64,0,0,0
.byte 0,0,0,17,0,0,0,0,128,128,227,0,0,0,0,0
.byte 6,168,2,0,0,0,0,0,0,84,1,0,0,0,0,0
.byte 128,188,239,0,0,0,0,0,2,18,0,140,0,0,0,0
.byte 0,1,0,0,0,0,0,0
