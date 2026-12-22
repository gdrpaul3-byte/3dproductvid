"""Record measurements from the actual published files, preserving the v4 section."""
from base import *
def publish():
    c=read('checks')
    val=read('validation')
    s=val['summary']
    frames=val['frames']
    geo=read('clearance')
    plates=read('cycles')
    composite=read('composite')
    r=composite['rows']
    assert len(c)==len(geo)==len(frames)==len(r)==N
    assert all(hashlib.sha256((OUT/k).read_bytes()).hexdigest()==v['sha256'] for k,v in s['videos'].items())
    mn=min(min(v['clearance_y']) for v in geo)
    mx=max(max(v['clearance_y']) for v in geo)
    count=sum(max(v['clearance_y'])<=1 for v in geo)
    text='\n'.join(f"|{name}|{s[key]['motion_mm']:.3f}mm|{s[key]['mean_mae']:.4f}|{s[key]['peak_mae']:.4f}|" for name,key in [('시작 0~14','opening'),('중간 15~194','middle'),('끝 195~209','closing')])
    rgb=' / '.join(f'{v:.1f}' for v in s['rgb'])
    p=OUT/'REPORT.md'
    head='<a id="relax-insert"></a>'
    doc=p.read_text().split(head)[0].rstrip()
    report=f"""
{head}

## relax insert · 등 근육을 따라 흐르는 빛

[클린본](relax_insert_v1_clean.mp4) · [문구 포함본](relax_insert_v1.mp4) · [검수 시트](relax_v1_contact.jpg) · [대표 프레임](relax_v1_still.png) · [문구 배치](relax_v1_notice.jpg)

실사 장면 사이에서 안마의 압력과 이완을 한 호흡으로 이어 주는 **7.00초** 후사면 인서트다. 두 버전 모두 960×540, 30fps, 210프레임, H.264, 무음이다. 미리보기 우선 요청에 맞춰 렌더 크기를 유지했다. 문구 포함본은 오른쪽 아래에 “이해를 돕기 위한 연출 이미지”를 넣고 오른쪽 50px, 아래 29px를 비웠다. 두 버전의 장면과 길이는 같다.

### 편집과 동작

|시점|화면에서 보이는 변화|최대 피부 눌림|해당 동작 중 최대 근육 변위|
|---|---|---:|---:|
|1.77초 · f53|첫 눌림 뒤 근육결을 따라 빛이 퍼짐|{c[53]['skin']:.2f}mm|{max(q['muscle'] for q in c[:103]):.2f}mm|
|3.43초 · f103|살짝 닿은 상태로 압력 이완|{c[103]['skin']:.2f}mm|{c[103]['muscle']:.2f}mm|
|4.73초 · f142|두 번째 눌림 뒤 천천히 이완|{c[142]['skin']:.2f}mm|{max(q['muscle'] for q in c[103:]):.2f}mm|

- 캐리지는 1265.25mm에서 1224.00mm까지 한 방향으로 내려간다. 상하 이동 범위는 **{s['travel']:.2f}mm**다. 상단 좌우 중심 간격은 117.5→97.5mm, 하단은 104.5→87.0mm로 모였다가 벌어진다. 위아래를 살짝 엇갈리게 해 두 번의 압박에 리듬을 줬다. 상단과 하단의 순회전은 각각 {abs(c[-1]['spin'][0]):.1f}°, {abs(c[-1]['spin'][1]):.1f}°다. 편집 여백에서 암의 기울기를 평활화할 때 롤러 중심 높이에 1프레임 최대 0.011mm의 미세한 반대 변위가 생긴다.
- 위쪽 어깨부터 아래쪽 등까지 한 화면에 배치했다. 카메라는 방위 {s['angles'][0]}°, 고도 {s['angles'][1]}°, 고정 롤 {s['angles'][2]}°, 수평 화각 {s['fov']:.3f}°다. 컷이나 역방향 이동, 줌이 없다. 시작과 끝 각 15프레임 안에서는 빛결이 켜지지 않는다. 아래 수치는 클린본을 디코딩해 구간 안에서 인접한 두 프레임의 RGB 절대 차를 평균한 값이다. 색상 척도는 0~255다.

|프레임|캐리지 이동량|평균 차이|가장 큰 차이|
|---|---:|---:|---:|
{text}

### 색과 빛

롤러와 다중 링 허브, 금속 암은 [제작 시점 기구 소스](relax_v1_source.json)의 형상과 다크 재질로 렌더했다. 상단 두 줄 골과 하단 원통을 그대로 사용했다. 외주의 조명과 화이트 밸런스는 컷 전체에서 일정하다. 4차와 같은 HSV 기준으로 디코딩한 클린본의 보라색 외주 평균 RGB는 **{rgb}**, 채도는 **{s['mean_s']:.1f}**다. 기준 기구 3장 평균은 138.5 / 119.5 / 206.3, 채도 109.1이었다.

네이비 배경 위에 피부의 점과 림을 남기고, 뼈와 추간판은 낮은 불투명도로 처리했다. 두 번의 압박이 풀리면서 기존 척추기립근·승모근·능형근의 표면 좌표에 붙인 청백색 조명이 롤러가 지나온 방향으로 퍼져 사라진다. 섬유 방향은 표면 음영으로 표현했다. 붉은색이나 주황색 열원, 통증 표식, 효과 전후 비교는 사용하지 않았다. 클린본의 전 화면에서 HSV H가 0~27 또는 171~179이고 S>55, V>145인 픽셀은 프레임당 최대 {s['warm_max']:,}개였다.

### 검증과 남은 한계

- [기하 검사](relax_v1_checks.json)에서 210프레임 모두 네 롤러, 암, 캐리지, 레일, 벨트와 피부·근육·뼈·추간판의 삼각형 교차 **0건**이다. 기구 내부에서는 벨트와 구동부, 각 롤러와 레일·캐리지·다른 롤러를 추가 검사했다. 골격과 추간판의 정점 및 면 해시는 전 프레임에서 4차와 동일했다. 원거리 피부·근육 {s['fixed_points']:,}개 표본의 최대 투영 이동은 {s['max_displacement_px']:.2f}px다.
- [피부 이격 검사](relax_v1_clearance.json)에서 등 방향으로 0.25mm 간격으로 표본화한 각 롤러와 피부의 최소 간격은 전체 {mn:.3f}~{mx:.3f}mm였다. 네 롤러 모두 간격 1mm 이내인 프레임은 {count}장이다. 눌림의 프레임 간 최대 정점 변위는 {s['max_delta_mm']:.3f}mm다.
- [깊이 검사](relax_v1_composite.json)에서 {s['depth_samples']:,}개 표본의 레이어 순위 오류는 0건이었다. 롤러가 화면 가장자리에 가장 가까울 때도 {s['min_clearance_px']:.1f}px 여백이 남는다. [두 영상 디코딩과 프레임 통계](relax_v1_validation.json)에 파일별 SHA-256도 기록했다.
- 정밀한 동작 설명보다 압력과 이완이 읽히도록 조정했다. 0.43mm/모델 단위는 가정값이다. 암 기울기 {min(v['pitch'] for v in c):.2f}~{max(v['pitch'] for v in c):.2f}°, 폭과 압력 곡선, 피부·근육 변형과 빛결은 광고용 연출이다. 청백색은 시원한 감각을 표현한다. 실제 온도나 치료 효과를 나타내지 않는다. [광배근 누락](PARTS.md)은 유지했고 일부 근육 다발 사이의 어두운 틈이 보인다.
- 가림을 줄이기 위해 레일과 외곽 덮개를 화면에서 걷어냈다. 감속부는 중간 시점의 반사광을 실제로 움직이는 3D 메시 위에 재투영해 반투명으로 연결했다. 이 부분의 광택 변화는 제한되며, 8샘플로 매 프레임 렌더한 금속 암은 반사에 미세한 차이가 남을 수 있다.
- [Cycles 기구 패스](relax_v1_cycles.json)는 Blender 한 대에서 3스레드로 순차 처리했다. 사용한 패스의 렌더 시간 합계는 {sum(q['seconds'] for q in plates):.1f}초, Blender 종료 후 인체 합성과 두 영상 인코딩은 {composite['seconds']:.1f}초다. 4차 두 영상은 이전 해시와 일치했다. [출처 및 변경 내역](CREDITS.md)

**스틸 검수** · [초기 구도](relax_v1_look_01.jpg) · [후사면 비교](relax_v1_look_02.jpg) · [산란광과 금속](relax_v1_look_03.jpg) · [구동부 투시](relax_v1_look_04.jpg) · [최종 스틸](relax_v1_look_05.jpg)
"""
    p.write_text(doc+'\n'+report)
    cp=OUT/'CREDITS.md'
    text=cp.read_text().split('## relax insert')[0].rstrip()
    cp.write_text(text+'''

## relax insert

BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [사용 부위와 누락 부위](PARTS.md)

인체 인서트 두 영상과 스틸에서 기존 인체에 피부·근육의 국소 눌림과 복원, 표면 섬유와 도트, 반투명 음영과 청백색 빛결을 적용했다. 뼈와 추간판은 고정했다. 기구는 프로젝트의 롤러·허브·암과 금속 재질을 사용하고 시점, 조명, 노출, 투시 범위와 동작을 조정했다. 안내 문구와 검수 시트 서체는 Apple SD Gothic Neo다.
''')
if __name__=='__main__':publish()
