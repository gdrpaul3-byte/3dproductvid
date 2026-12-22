# BodyParts3D 4.0 · 사용 부위

제공된 is_a 계층 두 표와 ZIP의 OBJ를 대조했다. 같은 파일이 여러 상위 개념에 속해도 한 번만 사용했다. 위치는 원본 정점 높이 Z의 평균(mm)이다.

- C1 atlas와 C2 axis 포함 경추 7개, 흉추 12개, 요추 5개, 통합 천골 1개다. 천골 안의 분절은 분리하지 않았다.
- 추간판 23개를 사용했다. C1–C2에 별도 판을 추가하지 않았다. T12라는 전용 판 이름은 없다. FJ3211은 FMA10446의 일반 판으로, FJ3210과 FJ3212 사이에 있고 T12 하단과 L1 상단에 걸쳐 있어 T12–L1로 추정했다.
- FJ1543과 FJ1543M은 극근의 상부 요소로 묶여 있다. 별도 세부 명칭은 부여하지 않았다.
- **광배근 누락**. 제공된 두 목록과 ZIP 내 헤더에서 latissimus dorsi에 대응하는 요소를 확인할 수 없었다. 다른 부위를 복제하거나 대체 형상을 만들지 않았다.
- 쇄골·위팔뼈와 흉골도 어깨와 흉곽 위치를 위해 포함했다. 머리 전면과 골반 아래는 렌더에서 감쇠한다.

|분류|영문명|FMA|OBJ|Z mm|
|---|---|---|---|---:|
|spine|atlas|FMA12519|FJ3176.obj|1471.3|
|spine|axis|FMA12520|FJ3177.obj|1452.4|
|spine|third cervical vertebra|FMA12521|FJ3161.obj|1434.7|
|spine|fourth cervical vertebra|FMA12522|FJ3164.obj|1421.3|
|spine|fifth cervical vertebra|FMA12523|FJ3167.obj|1405.7|
|spine|sixth cervical vertebra|FMA12524|FJ3170.obj|1391.8|
|spine|seventh cervical vertebra|FMA12525|FJ3172.obj|1378.8|
|spine|first thoracic vertebra|FMA9165|FJ3158.obj|1362.1|
|spine|second thoracic vertebra|FMA9187|FJ3160.obj|1346.7|
|spine|third thoracic vertebra|FMA9209|FJ3163.obj|1324.9|
|spine|fourth thoracic vertebra|FMA9248|FJ3166.obj|1300.8|
|spine|fifth thoracic vertebra|FMA9922|FJ3169.obj|1274.8|
|spine|sixth thoracic vertebra|FMA9945|FJ3171.obj|1247.5|
|spine|seventh thoracic vertebra|FMA9968|FJ3173.obj|1218.5|
|spine|eighth thoracic vertebra|FMA9991|FJ3174.obj|1190.1|
|spine|ninth thoracic vertebra|FMA10014|FJ3175.obj|1164.1|
|spine|tenth thoracic vertebra|FMA10037|FJ3154.obj|1133.8|
|spine|eleventh thoracic vertebra|FMA10059|FJ3155.obj|1107.4|
|spine|twelfth thoracic vertebra|FMA10081|FJ3156.obj|1078.5|
|spine|first lumbar vertebra|FMA13072|FJ3157.obj|1046.4|
|spine|second lumbar vertebra|FMA13073|FJ3159.obj|1018.7|
|spine|third lumbar vertebra|FMA13074|FJ3162.obj|990.6|
|spine|fourth lumbar vertebra|FMA13075|FJ3165.obj|963.7|
|spine|fifth lumbar vertebra|FMA13076|FJ3168.obj|933.6|
|sacrum|sacrum|FMA16202|FJ3393.obj|870.3|
|disk|intervertebral disk of axis|FMA25058|FJ3202.obj|1446.8|
|disk|intervertebral disk of third cervical vertebra|FMA13896|FJ3213.obj|1429.9|
|disk|intervertebral disk of fourth cervical vertebra|FMA13897|FJ3218.obj|1415.2|
|disk|intervertebral disk of fifth cervical vertebra|FMA13898|FJ3219.obj|1398.5|
|disk|intervertebral disk of sixth cervical vertebra|FMA13899|FJ3220.obj|1383.1|
|disk|intervertebral disk of seventh cervical vertebra|FMA13900|FJ3221.obj|1366.2|
|disk|intervertebral disk of first thoracic vertebra|FMA10458|FJ3222.obj|1349.3|
|disk|intervertebral disk of second thoracic vertebra|FMA13495|FJ3223.obj|1328.9|
|disk|intervertebral disk of third thoracic vertebra|FMA13500|FJ3224.obj|1306.4|
|disk|intervertebral disk of fourth thoracic vertebra|FMA13501|FJ3203.obj|1284.5|
|disk|intervertebral disk of fifth thoracic vertebra|FMA13502|FJ3204.obj|1259.8|
|disk|intervertebral disk of sixth thoracic vertebra|FMA13503|FJ3205.obj|1234.4|
|disk|intervertebral disk of seventh thoracic vertebra|FMA13504|FJ3206.obj|1207.0|
|disk|intervertebral disk of eighth thoracic vertebra|FMA13505|FJ3207.obj|1181.4|
|disk|intervertebral disk of ninth thoracic vertebra|FMA13506|FJ3208.obj|1156.3|
|disk|intervertebral disk of tenth thoracic vertebra|FMA13507|FJ3209.obj|1127.1|
|disk|intervertebral disk of eleventh thoracic vertebra|FMA13508|FJ3210.obj|1099.1|
|disk|intervertebral disk|FMA10446|FJ3211.obj|1070.2|
|disk|intervertebral disk of first lumbar vertebra|FMA16033|FJ3212.obj|1040.1|
|disk|intervertebral disk of second lumbar vertebra|FMA16034|FJ3214.obj|1007.9|
|disk|intervertebral disk of third lumbar vertebra|FMA16035|FJ3215.obj|973.6|
|disk|intervertebral disk of fourth lumbar vertebra|FMA16036|FJ3216.obj|941.8|
|disk|intervertebral disk of fifth lumbar vertebra|FMA16037|FJ3217.obj|909.3|
|ribs|right first rib|FMA7857|FJ3334.obj|1345.4|
|ribs|left first rib|FMA7987|FJ3228.obj|1345.0|
|ribs|left second rib|FMA8012|FJ3229.obj|1327.3|
|ribs|right second rib|FMA7882|FJ3336.obj|1326.2|
|ribs|right third rib|FMA7909|FJ3338.obj|1302.3|
|ribs|left third rib|FMA8039|FJ3230.obj|1302.3|
|ribs|manubrium|FMA7486|FJ3290.obj|1298.9|
|ribs|left fourth rib|FMA8148|FJ3231.obj|1272.8|
|ribs|right fourth rib|FMA7957|FJ3340.obj|1272.2|
|ribs|left fifth rib|FMA8093|FJ3232.obj|1245.2|
|ribs|right fifth rib|FMA8066|FJ3342.obj|1245.2|
|ribs|body of sternum|FMA7487|FJ3178.obj|1223.9|
|ribs|left sixth rib|FMA8202|FJ3233.obj|1210.8|
|ribs|right sixth rib|FMA8175|FJ3344.obj|1210.7|
|ribs|left seventh rib|FMA8256|FJ3234.obj|1185.2|
|ribs|right seventh rib|FMA8229|FJ3346.obj|1184.0|
|ribs|xiphoid process|FMA7488|FJ3153.obj|1177.4|
|ribs|right eighth rib|FMA8283|FJ3347.obj|1153.2|
|ribs|left eighth rib|FMA8310|FJ3235.obj|1152.9|
|ribs|right ninth rib|FMA8364|FJ3348.obj|1128.4|
|ribs|left ninth rib|FMA8391|FJ3236.obj|1127.0|
|ribs|right tenth rib|FMA8445|FJ3330.obj|1099.9|
|ribs|left tenth rib|FMA8472|FJ3225.obj|1099.7|
|ribs|left eleventh rib|FMA8532|FJ3226.obj|1071.1|
|ribs|right eleventh rib|FMA8531|FJ3331.obj|1069.1|
|ribs|right twelfth rib|FMA8533|FJ3332.obj|1054.4|
|ribs|left twelfth rib|FMA8534|FJ3227.obj|1054.3|
|girdle|right clavicle|FMA13322|FJ3362.obj|1336.0|
|girdle|left clavicle|FMA13323|FJ3237.obj|1334.9|
|girdle|right scapula|FMA13395|FJ3384.obj|1302.5|
|girdle|left scapula|FMA13396|FJ3279.obj|1302.0|
|girdle|right humerus|FMA23130|FJ3368.obj|1199.8|
|girdle|left humerus|FMA23131|FJ3262.obj|1190.2|
|pelvis|left hip bone|FMA16587|FJ3288.obj|844.1|
|pelvis|right hip bone|FMA16586|FJ3152.obj|842.2|
|skull|left parietal bone|FMA52789|FJ3274.obj|1594.6|
|skull|right parietal bone|FMA52788|FJ3380.obj|1591.8|
|skull|frontal bone|FMA52734|FJ3200.obj|1564.1|
|skull|occipital bone|FMA52735|FJ3309.obj|1527.3|
|skull|left nasal bone|FMA53648|FJ3272.obj|1519.1|
|skull|right nasal bone|FMA53647|FJ3378.obj|1517.8|
|skull|sphenoid bone|FMA52736|FJ3394.obj|1516.0|
|skull|right lacrimal bone|FMA53645|FJ3371.obj|1514.7|
|skull|ethmoid|FMA52740|FJ3199.obj|1513.0|
|skull|right temporal bone|FMA52738|FJ3386.obj|1512.5|
|skull|left temporal bone|FMA52739|FJ3281.obj|1512.3|
|skull|left lacrimal bone|FMA53646|FJ3265.obj|1510.3|
|skull|left zygomatic bone|FMA52893|FJ3287.obj|1506.7|
|skull|right zygomatic bone|FMA52892|FJ3392.obj|1504.5|
|skull|vomer|FMA9710|FJ3395.obj|1495.5|
|skull|left palatine bone|FMA53656|FJ3273.obj|1491.7|
|skull|right palatine bone|FMA53655|FJ3379.obj|1491.3|
|skull|left inferior nasal concha|FMA54738|FJ3263.obj|1490.3|
|skull|right inferior nasal concha|FMA54737|FJ3369.obj|1490.1|
|skull|right maxilla|FMA53649|FJ3375.obj|1483.7|
|skull|left maxilla|FMA53650|FJ3269.obj|1482.8|
|skull|mandible|FMA52748|FJ3289.obj|1461.2|
|erector|left longissimus capitis|FMA22756|FJ1533M.obj|1414.9|
|erector|right longissimus capitis|FMA22754|FJ1533.obj|1414.9|
|erector|spinalis|FMA77179|FJ1543M.obj|1383.9|
|erector|spinalis|FMA77179|FJ1543.obj|1383.8|
|erector|right longissimus cervicis|FMA22757|FJ1534.obj|1359.6|
|erector|left longissimus cervicis|FMA22758|FJ1534M.obj|1359.4|
|erector|left iliocostalis cervicis|FMA22745|FJ1526M.obj|1335.2|
|erector|right iliocostalis cervicis|FMA22744|FJ1526.obj|1335.2|
|erector|left iliocostalis thoracis|FMA22743|FJ1528M.obj|1220.4|
|erector|right iliocostalis thoracis|FMA22742|FJ1528.obj|1220.3|
|erector|right spinalis thoracis|FMA22779|FJ1544.obj|1157.3|
|erector|left spinalis thoracis|FMA22780|FJ1544M.obj|1156.8|
|erector|left longissimus thoracis|FMA22753|FJ1535M.obj|1127.7|
|erector|right longissimus thoracis|FMA22751|FJ1535.obj|1127.7|
|erector|right iliocostalis lumborum|FMA22740|FJ1527.obj|995.0|
|erector|left iliocostalis lumborum|FMA22741|FJ1527M.obj|994.9|
|trap|descending part of right trapezius|FMA33586|FJ1521.obj|1412.5|
|trap|descending part of left trapezius|FMA33587|FJ1521M.obj|1412.3|
|trap|transverse part of left trapezius|FMA33585|FJ1554M.obj|1343.3|
|trap|transverse part of right trapezius|FMA33584|FJ1554.obj|1343.2|
|trap|ascending part of right trapezius|FMA33581|FJ1520.obj|1245.7|
|trap|ascending part of left trapezius|FMA33583|FJ1520M.obj|1245.4|
|rhomboid|right rhomboid minor|FMA13383|FJ1537.obj|1335.1|
|rhomboid|left rhomboid minor|FMA13384|FJ1537M.obj|1335.1|
|rhomboid|right rhomboid major|FMA13381|FJ1536.obj|1282.4|
|rhomboid|left rhomboid major|FMA13382|FJ1536M.obj|1282.3|
|skin|skin|FMA7163|FJ2810.obj|768.7|
