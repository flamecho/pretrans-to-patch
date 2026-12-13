"""Current-title direct supplements and explicitly reviewed donor adaptations."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from project import L
SUPPLEMENTS = _ptp_config.value('supplements_a521ed284c')
for source, target in L.CHARACTER_NAMES.items():
    source = source + 'の“ご褒美絵巻～新婚生活編～”が解放されました。'
    SUPPLEMENTS[source] = f'已解锁{target}的“奖励绘卷～新婚生活篇～”。'
DEBUG = _ptp_config.value('debug_1f7992b051')
for key, label, step in [('BGM', '背景音乐', 5), ('LOOPSE', '循环音效', 5), ('STRMSE', '流式音效', 10), ('VOICE_TYPE', '语音', 10), ('VOICE_ID', '语音', 50)]:
    DEBUG[f'IDS_DEBUG_SOUND_{key}_INFO'] = f'播放{label}。#n○：播放\u3000□：停止\u3000△：重置\u3000←→：±1\u3000Ｌ＋←→：±{step}'
for key, step in [('FILE', 50), ('SURE', 5), ('TURN', 5)]:
    DEBUG[f'IDS_DEBUG_SKIP_{key}_INFO'] = f'○：执行\u3000△：重置\u3000←→：±1\u3000Ｌ＋←→：±{step}'
TEST = _ptp_config.value('test_8298426904')
READINGS = ['（Xue Shan Jia）', '（Zhi Hui Zhi Guo）', '（Da Ban Zhi Zhan）', '（Feng Ban Mu Fu）', '（Yin Xing Shu）', '（Zhen Ben）', '（Suo Lian）', '（Jiang Jun Da Ren）', '（Yu Qian Bi Wu）', '（Xiao Na Hu）', '（Dao Qiao Pei Sheng）', '（Zhen Tian Jia Pu Ti Si）', '（Zhen Tian Gao Deng Xiu Lian Yuan）', '（Zhen Tian Yong Shi Dui）', '（Bai Jin Wang Gong Shen Shi Cha Liao）', '（San Xian Zhi Yi）', '（Ren Zhe Ji Xing）', '（Te Bie Cha Wu Dian Yuan）', '（Yi Da Jia）', '（Hu）', '（De Chuan Can Dang）', '（Te Zhi Shou Li Jian）', '（Huo Che）', '（Ren Ou）', '（Ba Wang De Ya Cheng）', '（Ba Fang Shou Li Jian）', '（Fu Yu Shi Kong De Chuang Sheng Zhe）', '（Shi Hui）', '（Xing Yue Ye Wan Sheng Jie Cha Wu）', '（Shen Hun Dian Dao Zhi Shu）', '（You Li Jia）', '（Fang Shen Sheng）', '（Luo Yan Gao）', '（Long Wang）', '（Zhen Hun Kong Jian）', '（Wo）']
