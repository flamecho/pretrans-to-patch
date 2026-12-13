raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
seed = 0
RAND_MULTIPLIER = 214013
RAND_INCREMENT = 2531011
RAND_MAX = 32767
MAX_INT32 = 2147483647
KC0 = 3000
KC1 = 20000
KC2 = 200
HAS_LIB = False
import ctypes, os
try:
    if os.name == 'nt':
        libc = ctypes.CDLL('MSVCRT')
    else:
        libc = ctypes.CDLL('libc.so.6')
    HAS_LIB = True
except:
    pass

def get_seed():
    global seed
    return seed

def srand_my(s):
    global seed
    seed = s

def rand_my(mask: int=RAND_MAX):
    global seed
    seed = seed * RAND_MULTIPLIER + RAND_INCREMENT & MAX_INT32
    return seed >> 16 & mask
srand = libc.srand if HAS_LIB else srand_my
rand = libc.rand if HAS_LIB else rand_my
Nk = 4
Nb = 4
Nr = 10
AES_KEY_EXP_SIZE = 176
AES_KEY_SIZE = 16
AES_IV_SIZE = 16
AES_BLOCKLEN = 16
AES_ROUND_KEY_SIZE = AES_KEY_EXP_SIZE + AES_IV_SIZE
PW_SIZE = 15
sbox = [99, 124, 119, 123, 242, 107, 111, 197, 48, 1, 103, 43, 254, 215, 171, 118, 202, 130, 201, 125, 250, 89, 71, 240, 173, 212, 162, 175, 156, 164, 114, 192, 183, 253, 147, 38, 54, 63, 247, 204, 52, 165, 229, 241, 113, 216, 49, 21, 4, 199, 35, 195, 24, 150, 5, 154, 7, 18, 128, 226, 235, 39, 178, 117, 9, 131, 44, 26, 27, 110, 90, 160, 82, 59, 214, 179, 41, 227, 47, 132, 83, 209, 0, 237, 32, 252, 177, 91, 106, 203, 190, 57, 74, 76, 88, 207, 208, 239, 170, 251, 67, 77, 51, 133, 69, 249, 2, 127, 80, 60, 159, 168, 81, 163, 64, 143, 146, 157, 56, 245, 188, 182, 218, 33, 16, 255, 243, 210, 205, 12, 19, 236, 95, 151, 68, 23, 196, 167, 126, 61, 100, 93, 25, 115, 96, 129, 79, 220, 34, 42, 144, 136, 70, 238, 184, 20, 222, 94, 11, 219, 224, 50, 58, 10, 73, 6, 36, 92, 194, 211, 172, 98, 145, 149, 228, 121, 231, 200, 55, 109, 141, 213, 78, 169, 108, 86, 244, 234, 101, 122, 174, 8, 186, 120, 37, 46, 28, 166, 180, 198, 232, 221, 116, 31, 75, 189, 139, 138, 112, 62, 181, 102, 72, 3, 246, 14, 97, 53, 87, 185, 134, 193, 29, 158, 225, 248, 152, 17, 105, 217, 142, 148, 155, 30, 135, 233, 206, 85, 40, 223, 140, 161, 137, 13, 191, 230, 66, 104, 65, 153, 45, 15, 176, 84, 187, 22]
Rcon = [141, 1, 2, 4, 8, 16, 32, 64, 128, 27, 54]

def keyExpansion(pRoundKey, pKey):
    tempa = [0, 0, 0, 0]
    for i in range(Nk):
        pRoundKey[i * 4 + 0] = pKey[i * 4 + 0]
        pRoundKey[i * 4 + 1] = pKey[i * 4 + 1]
        pRoundKey[i * 4 + 2] = pKey[i * 4 + 2]
        pRoundKey[i * 4 + 3] = pKey[i * 4 + 3]
    for i in range(Nk, Nb * (Nr + 1)):
        k = (i - 1) * 4
        tempa[0] = pRoundKey[k + 0]
        tempa[1] = pRoundKey[k + 1]
        tempa[2] = pRoundKey[k + 2]
        tempa[3] = pRoundKey[k + 3]
        if i % Nk == 0:
            u8tmp = tempa[0]
            tempa[0] = tempa[1]
            tempa[1] = tempa[2]
            tempa[2] = tempa[3]
            tempa[3] = u8tmp
            tempa[0] = sbox[tempa[0]] ^ Rcon[i // Nk]
            tempa[1] = sbox[tempa[1]] >> 4
            tempa[2] = ~sbox[tempa[2]]
            tempa[3] = sbox[tempa[3]] >> 7 | sbox[tempa[3]] << 1
        j = i * 4
        k = (i - Nk) * 4
        pRoundKey[j + 0] = pRoundKey[k + 0] ^ tempa[0]
        pRoundKey[j + 1] = pRoundKey[k + 1] ^ tempa[1]
        pRoundKey[j + 2] = pRoundKey[k + 2] ^ tempa[2]
        pRoundKey[j + 3] = pRoundKey[k + 3] ^ tempa[3]

def addRoundKey(pState, round, pRoundKey):
    for i in range(AES_KEY_SIZE):
        pState[i] ^= pRoundKey[round * AES_KEY_SIZE + i]

def subBytes(pState):
    for i in range(AES_KEY_SIZE):
        pState[i] = sbox[pState[i]]

def shiftRows(pState):
    temp = pState[1]
    pState[1] = pState[5]
    pState[5] = pState[9]
    pState[9] = pState[13]
    pState[13] = temp
    temp = pState[2]
    pState[2] = pState[10]
    pState[10] = temp
    temp = pState[6]
    pState[6] = pState[14]
    pState[14] = temp
    temp = pState[3]
    pState[3] = pState[15]
    pState[15] = pState[11]
    pState[11] = pState[7]
    pState[7] = temp

def xtime(x):
    return x << 1 ^ (x >> 7 & 1) * 27

def mixColumns(pState):
    tmp = 0
    t = 0
    for i in range(4):
        t = pState[0]
        tmp = pState[1] ^ pState[0] ^ pState[2] ^ pState[3]
        pState[0] ^= tmp ^ xtime(pState[1] ^ pState[0])
        pState[1] ^= tmp ^ xtime(pState[2] ^ pState[1])
        pState[2] ^= tmp ^ xtime(pState[2] ^ pState[3])
        pState[3] ^= tmp ^ xtime(pState[3] ^ t)
        pState = pState[4:]

def cipher(pState, pRoundKey):
    addRoundKey(pState, 0, pRoundKey)
    for round in range(1, Nr):
        subBytes(pState)
        shiftRows(pState)
        mixColumns(pState)
        addRoundKey(pState, round, pRoundKey)
    subBytes(pState)
    shiftRows(pState)
    addRoundKey(pState, Nr, pRoundKey)

def aesCtrXCrypt(pData, pKey, size):
    state = [0] * AES_BLOCKLEN
    pIv = pKey[AES_KEY_EXP_SIZE:]
    bi = AES_BLOCKLEN
    for i in range(size):
        bi += 1
        if bi == AES_BLOCKLEN:
            state[:] = pIv[:]
            cipher(state, pKey)
            for j in range(AES_BLOCKLEN - 1, -1, -1):
                if pIv[j] == 255:
                    pIv[j] = 0
                    continue
                pIv[j] += 1
                break
            bi = 0
        pData[i] ^= state[bi]

class CryptData:

    def __init__(self):
        self.keyBytes = [0] * 4
        self.seedBytes = [0] * 4
        self.gameDatBytes = []
        self.dataSize = 0
        self.seed1 = 0
        self.seed2 = 0

class RngData:
    OUTER_VEC_LEN = 32
    INNER_VEC_LEN = 256
    DATA_VEC_LEN = 48

    def __init__(self):
        self.seed1 = 0
        self.seed2 = 0
        self.counter = 0
        self.data = [[0] * INNER_VEC_LEN for _ in range(OUTER_VEC_LEN)]

    def Reset(self):
        self.seed1 = 0
        self.seed2 = 0
        self.counter = 0
        self.data = [[0] * RngData.INNER_VEC_LEN for _ in range(RngData.OUTER_VEC_LEN)]

def customRng1(rd):
    state = 0
    stateMod = 0
    seedP1 = rd.seed1 ^ (rd.seed1 << 11 ^ rd.seed1) >> 8
    seed = rd.seed1 << 11 ^ seedP1
    state = 1664525 * seed + 1013904223
    if 13 * seedP1 + 95 & 1 == 0:
        stateMod = state // 8
    else:
        stateMod = state * 4
    state ^= stateMod
    if state & 1024 != 0:
        state ^= state << 21
        stateMod = state >> 9
    else:
        state ^= state * 4
        stateMod = state >> 22
    state ^= stateMod
    if state & 1048575 == 0:
        state += 256
    rd.seed1 = state
    return state

def customRng2(rd):
    stateMod = 0
    state = 0
    seed = rd.seed1
    state = 1664525 * seed + 1013904223
    stateMod = (seed & 7) + 1
    if state % 3:
        if state % 3 == 1:
            state ^= state >> stateMod
        else:
            state = ~state + (state << stateMod)
    else:
        state ^= state << stateMod
    if state:
        if not state & 65535:
            state ^= 1437226410
    else:
        state = 1522671
    rd.seed1 = state
    return state

def customRng3(rd):
    state = 0
    seed = rd.seed2
    state = 1566083941 * rd.seed2 ^ 292331520 * rd.seed2
    state ^= state >> 17 ^ 32 * (state ^ state >> 17)
    state = 69069 * (state ^ (state ^ state >> 11) & 1073741823)
    if state:
        if not state & 65535:
            state ^= 1504112961
        if state & 1048575 == 0:
            state += 256
    else:
        state = 1566083941
    rd.seed2 = state
    return state

def rngChain(rd, data):
    for i, d in enumerate(data):
        rn = customRng2(rd)
        d = rn ^ customRng3(rd)
        if rd.counter + 1 & 1 == 0:
            d += customRng3(rd)
        if not rd.counter % 3:
            d ^= customRng1(rd) + 3
        if not rd.counter % 7:
            d += customRng3(rd) + 1
        if rd.counter & 7 == 0:
            d *= customRng1(rd)
        if not (i + rd.seed1) % 5:
            d ^= customRng1(rd)
        if not rd.counter % 9:
            d += customRng2(rd) + 4
        if not rd.counter % 24:
            d += customRng2(rd) + 7
        if not rd.counter % 31:
            d += 3 * customRng3(rd)
        if not rd.counter % 61:
            d += customRng3(rd) + 1
        if not rd.counter % 161:
            d += customRng2(rd)
        if rn & 65535 == 256:
            d += 3 * customRng3(rd)
        rd.counter += 1

def runCrypt(rd, seed1, seed2):
    rd.seed1 = seed1
    rd.seed2 = seed2
    rd.counter = 0
    srand(seed1)
    for i in range(rd.data.size()):
        rngChain(rd, rd.data[i])

def aLotOfRngStuff(rd, a2, a3, idx, cryptData):
    itrs = 20
    for i in range(itrs):
        idx1 = (a2 ^ customRng1(rd)) & 31
        idx2 = (a3 ^ customRng2(rd)) & 255
        a3 = rd.data[idx1][idx2]
        switch_val = (a2 + rd.counter) % 20
        if switch_val == 1:
            rngChain(rd, rd.data[a2 + 5 & 31])
        elif switch_val == 2:
            a3 ^= customRng1(rd)
        elif switch_val == 5:
            if a2 & 1048575 == 0:
                cryptData[idx] ^= customRng3(rd)
        elif switch_val == 9 or switch_val == 14:
            cryptData[customRng2(rd) % 48] += a3
        elif switch_val == 11:
            cryptData[idx] ^= customRng1(rd)
        elif switch_val == 17:
            itrs += 1
        elif switch_val == 19:
            if a2 & 65535 == 0:
                cryptData[idx] ^= customRng2(rd)
        a2 += customRng3(rd)
        if itrs > 50:
            itrs = 50
    cryptData[idx] += a3

def aesKeyGen(cd, rd, aesKey, aesIv):
    runCrypt(rd, cd.seedBytes[0], cd.seedBytes[1])
    cryptData = [0] * RngData.DATA_VEC_LEN
    for i in range(RngData.DATA_VEC_LEN):
        aLotOfRngStuff(rd, i + cd.seedBytes[3], cd.seedBytes[2] - i, i, cryptData)
    seed = cd.seedBytes[1] ^ cd.seedBytes[2]
    srand(seed)
    indexes = list(range(RngData.DATA_VEC_LEN))
    resData = [0] * RngData.DATA_VEC_LEN
    for i in range(RngData.DATA_VEC_LEN):
        rn = rand(65535) % RngData.DATA_VEC_LEN
        old = indexes[i]
        indexes[i] = indexes[rn]
        indexes[rn] = old
    for i in range(RngData.DATA_VEC_LEN):
        resData[i] = cryptData[indexes[i]]
    aesKey[:] = resData[:AES_KEY_SIZE]
    aesIv[:] = resData[AES_KEY_SIZE:AES_KEY_SIZE + AES_IV_SIZE]

def genMTSeed(seeds):
    seedP1 = (seeds[1] | seeds[0] << 8) << 8
    seedP2 = ((seeds[2] | seedP1) << 13 ^ (seeds[2] | seedP1)) >> 17 ^ (seeds[2] | seedP1) << 13 ^ (seeds[2] | seedP1)
    seed = 32 * seedP2 ^ seedP2
    return seed

class mt19937:
    u, d = (11, 4294967295)
    s, b = (7, 2636928640)
    t, c = (15, 4022730752)
    l = 18
    n = 624

    def to_int32(self, x):
        return x & 4294967295

    def __init__(self, seed):
        w = 32
        r = 31
        f = 1812433253
        self.m = 397
        self.a = 2567483615
        self.MT = [0] * self.n
        self.index = self.n + 1
        self.lower_mask = (1 << r) - 1
        self.upper_mask = self.to_int32(~self.lower_mask)
        self.MT[0] = self.to_int32(seed)
        for i in range(1, self.n):
            self.MT[i] = self.to_int32(f * (self.MT[i - 1] ^ self.MT[i - 1] >> w - 2) + i)

    def rand(self, mask=None):
        if self.index >= self.n:
            self.twist()
            self.index = 0
        y = self.MT[self.index]
        y = y ^ y >> self.u & self.d
        y = y ^ y << self.s & self.b
        y = y ^ y << self.t & self.c
        y = y ^ y >> self.l
        self.index += 1
        return y & mask if mask is not None else self.to_int32(y)

    def twist(self):
        for i in range(0, self.n):
            x = (self.MT[i] & self.upper_mask) + (self.MT[(i + 1) % self.n] & self.lower_mask)
            xA = x >> 1
            if x % 2 != 0:
                xA = xA ^ self.a
            self.MT[i] = self.MT[(i + self.m) % self.n] ^ xA

def untemper(y):
    y ^= y >> mt19937.l
    y ^= y << mt19937.t & mt19937.c
    for i in range(7):
        y ^= y << mt19937.s & mt19937.b
    for i in range(3):
        y ^= y >> mt19937.u & mt19937.d
    return y

def decrpytProV2P1(data, seed):
    NUM_RNDS = 128
    myrng = mt19937(seed)
    rnds = [myrng.rand(255) for _ in range(NUM_RNDS)]
    for i in range(10, len(data)):
        data[i] ^= rnds[i % NUM_RNDS]

def initCryptProt(cd):
    fileSize = len(cd.gameDatBytes)
    if fileSize - 20 < 326:
        cd.dataSize = fileSize - 20
    else:
        cd.dataSize = 326
    decrpytProV2P1(cd.gameDatBytes, genMTSeed([cd.gameDatBytes[0], cd.gameDatBytes[3], cd.gameDatBytes[9]]))
    cd.keyBytes[:] = cd.gameDatBytes[11:15]
    cd.seedBytes[0] = cd.gameDatBytes[7] + 3 * cd.keyBytes[0]
    cd.seedBytes[1] = cd.keyBytes[1] ^ cd.keyBytes[2]
    cd.seedBytes[2] = cd.keyBytes[3] ^ cd.gameDatBytes[7]
    cd.seedBytes[3] = cd.keyBytes[2] + cd.gameDatBytes[7] - cd.keyBytes[0]
    cd.seed1 = cd.keyBytes[1] ^ cd.keyBytes[2]
    cd.seed2 = cd.keyBytes[1] ^ cd.keyBytes[2]

def decrypt_dat_v2(data):
    cd = CryptData()
    rd = RngData()
    cd.gameDatBytes = data
    initCryptProt(cd)
    runCrypt(rd, cd.seed1, cd.seed2)
    aesKey = [0] * AES_KEY_SIZE
    aesIv = [0] * AES_IV_SIZE
    aesKeyGen(cd, rd, aesKey, aesIv)
    roundKey = [0] * AES_ROUND_KEY_SIZE
    keyExpansion(roundKey, aesKey)
    roundKey[AES_KEY_EXP_SIZE:] = aesIv[:]
    aesCtrXCrypt(cd.gameDatBytes[20:], roundKey, cd.dataSize)
    return cd.gameDatBytes

def decrypt_dat_v1(data, seeds, intervals):
    for i, seed in enumerate(seeds):
        srand(seed)
        for j in range(0, len(data), intervals[i]):
            data[j] ^= rand(65535) >> 12 & 255
    return data

def decrypt_proj(data, s_proj_key):
    srand(s_proj_key)
    return bytearray([byte ^ rand(255) for byte in data])
