"""Generate readable PNG block diagrams for the report and offline demo."""
from src.config import ROOT,load_config
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch


def box(ax,x,y,w,h,text,color='#f1ede4'):
    patch=FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.03,rounding_size=.08',
        facecolor=color,edgecolor='#7e887d',lw=1)
    ax.add_patch(patch); ax.text(x+w/2,y+h/2,text,ha='center',va='center',fontsize=10)


def arrow(ax,a,b):
    ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=14,lw=1.3,color='#5b7064'))


def main():
    out=ROOT/'outputs/diagrams';out.mkdir(parents=True,exist_ok=True)
    plt.rcParams['font.family']='DejaVu Sans'
    fig,ax=plt.subplots(figsize=(14,7),layout='constrained');ax.set(xlim=(0,14),ylim=(0,7));ax.axis('off')
    ax.text(.2,6.6,'HỆ THỐNG TÌM KIẾM TIẾNG NHẠC CỤ BỘ DÂY',fontsize=17,weight='bold')
    ax.text(.2,5.9,'OFFLINE · LẬP CHỈ MỤC',fontsize=10,color='#8a6036')
    texts=[f"{load_config()['dataset']['expected_files']} WAV + metadata\n7–10 giây",'Kiểm tra + mono\n22.050 Hz + khử DC',
           'STFT chung\n4 nhóm · 55 chiều','Fit Z-score\nLưu vector MySQL']
    for i,t in enumerate(texts):
        x=.3+i*3.4;box(ax,x,4.5,3,1.05,t)
        if i<3:arrow(ax,(x+3,5.02),(x+3.4,5.02))
    ax.text(.2,3.85,'ONLINE · TRUY VẤN',fontsize=10,color='#8a6036')
    texts=['File truy vấn mới\nGiải mã + trích 55d','Z-score bằng\nμ/σ của chỉ mục',
           'Khoảng cách nhóm\nCân thang + trọng số','Top 5 + âm thanh\nQueryTrace B1–B5']
    for i,t in enumerate(texts):
        x=.3+i*3.4;box(ax,x,2.35,3,1.05,t,'#e5eee8')
        if i<3:arrow(ax,(x+3,2.87),(x+3.4,2.87))
    arrow(ax,(12,4.5),(12,4.0));arrow(ax,(12,4.0),(5.2,4.0));arrow(ax,(5.2,4.0),(5.2,3.4))
    ax.text(8.5,4.13,'Snapshot nhất quán từ CSDL',ha='center',fontsize=9)
    box(ax,4.6,.6,5,1,'Giao diện Streamlit · CLI\nCSV · PNG · JSON · WAV · ZIP','#f5ead9')
    arrow(ax,(12,2.35),(12,1.1));arrow(ax,(12,1.1),(9.6,1.1))
    fig.savefig(out/'architecture.png',dpi=180);plt.close(fig)
    fig,ax=plt.subplots(figsize=(13,8),layout='constrained');ax.set(xlim=(0,13),ylim=(0,8));ax.axis('off')
    ax.text(.2,7.6,'CSDL QUAN HỆ · 7 BẢNG NGHIỆP VỤ + INDEX_STATE',fontsize=16,weight='bold')
    nodes=[(.3,5.0,3.6,1.7,'audio_clips\nPK id · UK clip_id, filename\ninstrument · source_key\nsha256 · meta_json'),
           (4.7,5.0,3.6,1.7,'features\nPK (clip_pk, group_name)\ndim · raw float32 BLOB'),
           (9.1,5.0,3.6,1.7,'features_norm\nFK (clip_pk, group_name)\ndim · Z-score float32 BLOB'),
           (.3,2.55,3.6,1.6,'acoustic_summary\nPK/FK clip_pk\ncentroid · BW · rolloff\nZCR · RMS · flatness'),
           (4.7,2.55,3.6,1.6,'norm_stats\nPK (group_name, dim_index)\n55 mean_val / std_val'),
           (9.1,2.55,3.6,1.6,'feature_meta\nPK (group_name, dim_index)\n55 tên đặc trưng'),
           (2.45,.25,3.6,1.5,'index_state\nPK id=1 · version\nfingerprint · info_json'),
           (6.95,.25,3.6,1.5,'query_log\nquery hash · index_version\nsettings · Top 5 · distances')]
    for args in nodes:box(ax,*args)
    arrow(ax,(3.9,5.85),(4.7,5.85));arrow(ax,(8.3,5.85),(9.1,5.85));arrow(ax,(2.1,5),(2.1,4.15))
    ax.text(4.3,6.05,'1:n',fontsize=10,ha='center');ax.text(8.7,6.05,'1:1',fontsize=10,ha='center')
    ax.text(6.5,2.1,'norm_stats và feature_meta dùng khóa nhóm/chỉ số, không gắn FK vào từng clip.',fontsize=9,ha='center')
    arrow(ax,(6.05,1),(6.95,1));ax.text(6.5,1.25,'version*',fontsize=9,ha='center')
    ax.text(.3,7.0,'* Liên hệ version là logic; log cũ được giữ khi rebuild. WAV lưu trong data/audio.',fontsize=10)
    fig.savefig(out/'erd.png',dpi=180);plt.close(fig)
    print(out)


if __name__=='__main__':main()
