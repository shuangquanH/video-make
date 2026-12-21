# video-make

多 agent 协作工程：一个主 agent 做调度，若干项目 agent 各自负责自己的任务，目的是将图片/文字输出为视频，视频总时长不在刚开始执行时设置。

目录约定：每个项目按素材目录隔离，素材放 `material/<项目名>/`（测试项目可放 `test/<项目名>/`），该项目**全部产物放其自身的 `<项目素材目录>/output/` 子目录**内（article.txt、story.md、bible.md、cameras.json、reference/、prompts/、segment-*.mp4、final.mp4 等），不再集中到工程根部的全局 output/。本文档及所有 agent 规范中的 `<项目素材目录>` 指当前项目素材所在目录（如 `material/拳打镇关西/`、`test/film1/`），主 agent 派单时须替换为该项目实际绝对路径。

人员结构：主agent：你、子agent：图片整理：image-clear、文本整理：text-clear、剧本生成：story-creat、剧本审核：story-qa、设定档案生成：bible-creat、分镜头生成：camera-creat，分镜头审核：camera-qa，全篇基调生成：main-video-style，基调复查：main-video-style-qa，主要人物、场景、道具参考图生成：main-project-image，参考图审核：main-project-image-qa，分镜头视频提示词与整片基调生成：camera-prompt，分镜头视频提示词审核：camera-prompt-qa，片段视频生成：segment-video-make，片段视频审核：segment-video-make-qa。

连续性总原则：全片以 <项目素材目录>/output/bible.md（设定与连续性档案）为单一真源。人物外貌、场景布局、道具状态、剧情因果以 bible 为准，分镜写空间锚点、参考图按 bible 锁定块生成、提示词逐字回指 bible，任何环节不得自行改写已锁定设定；各审核环节须检查跨镜头连续性（人物一致、空间连续、剧情流畅），不通过即打回。此原则适用于任何小说/文章，不绑定具体素材。

工作流程：
1.用户提供制作视频所需素材。

2.主agent根据素材类型来分配任务。
    2.1.图片类素材：转交给image-clear，将图片里的文字提取出来，整理成完整的文章。
    2.2.文字类素材：转交text-clear。

3.text-clear将文字整理成完整的文章（去掉除原文外所有多余文字，如：出版社、出版时间、作者、作者背景等，只保留原文）。

4.story-creat完整阅读文章全文，根据文章内容，使用本项目的screenwriting skill将文章制作成符合文章风格的剧本，制作剧本时不要照搬原文，要对原文的画面、动作、细节做出补充。

5.story-qa完整阅读文章和剧本，进行对比审核，如果剧本的意思不符合原文，则打回重写剧本或者修改剧本。

6.bible-creat完整阅读剧本与原文，建立全片设定与连续性档案<项目素材目录>/output/bible.md：人物档案（静态外貌逐字锁定、动态状态按剧情编号、英文锁定身份块）、场景档案（固定布局、轴线、光向、must-have/forbidden）、道具档案、剧情时间线与因果、连续性约束清单。作为后续所有环节的单一真源，适用于任何题材。

7.camera-creat根据剧本和bible.md设计分镜头，每个固定的画面为一个镜头，即同一段镜头内不该有任何转场；每个镜头须写入空间锚点（人物相对位置、朝向、视线、关系轴线，回指bible对应场景的establishing设定），并标注涉及的人物/场景/道具id。将分镜头保存为json文件递交给camera-qa，格式为：{camera1：片段1，camera2：片段2，...}。

8.camera-qa完整阅读剧本全文、bible.md和json文件进行审核：除剧情一致性外，须核对同一场景连续镜头间人物位置/朝向/视线是否连续、是否越轴未声明、空间锚点是否与bible一致，发现不符即打回重新修改。

9.main-video-style完整阅读全文，根据内容给整部视频定基调，包括：视觉基调、情绪基调、声音基调、节奏基调，每个基调不超过一句话，生成保存到<项目素材目录>/output/prompts/tone.md供参考图以及全片各镜头复用。

10.main-video-style-qa对四句基调进行审核，是否有错别字，是否连贯等，不通过打回重写。

11.main-project-image阅读完整的json文件与bible.md，根据内容设计主要人物、场景、道具参考图的提示词(如果参考图提示词已提供，则省略该步骤)。人物的身份描述必须逐字复用bible的锁定身份块，场景须按bible的锚定布局/光向/must-have生成，确保不同镜头回指同一张参考图。根据全片的视觉基调和参考图提示词生成英文提示词，并将提示词内容保存到本项目，人物图生成576x1024竖屏全身正面镜头图、背景纯白；道具图生成1024x576横屏、背景纯白；场景图生成1024x576横屏且须有明确场景背景、禁止纯白。参考图分辨率须与成片画幅对齐（人物图竖屏9:16、场景与道具图16:9与视频一致），生成时必须显式传size不得省略走默认16MP。使用tela skill的文生图功能生成参考图片，不加任何滤镜，应该使用serve来生成图片而非cli生成，避免反复加载模型。

12.main-project-image-qa完整阅读json文件与bible.md后对参考图审核：人物外貌/服装是否与bible锁定块一致、场景布局/光向是否与bible锚点一致，同一人物跨图是否一致；不符合剧情或bible则打回重新修改，审核通过则关闭tela的serve服务释放显存占用。

13.camera-prompt根据json文件，开始走以下循环：
    1.将index设置为1，获取index片段的分镜头片段。
    2.根据index片段分析计算演绎该片段的视频所需时间，换算为tela合法的--frames帧数（24fps，合法帧数为5/22/39/56/73/90/107/124/141/192/243/362等17k+5序列）；生成符合tela提示词标准的英文提示词，提示词开头要按该片段内容判断要添加哪些整片基调的描述语言；**人物身份描述必须逐字复用bible的锁定身份块、场景与道具须回指bible锚点，只改动作/景别/运镜等变量，不得自行重写外貌或布局**；将时长与帧数回报给主agent，供后续生成与审核使用。
    3.camera-prompt-qa根据index的片段、bible.md来审核提示词（含整片基调描述、时长/帧数，及人物身份块/空间锚点是否与bible一致），如果不符合则打回重写。
    4.segment-video-make根据提示词和参考图生成视频，本阶段不使用tela serve、直接走CLI（tela render）并同步阻塞执行、不挂后台：需要参考图则用图生视频（ref）、添加参考图并显式传--preset anyflow2-ref2va；无需参考图则用文生视频并显式传--preset anyflow2-t2va --checkpoint minimax-h3-fl2va-int4.safetensors；两者均为本机已装的anyflow2 4-step加速方案，必须显式传preset，不得省略而落到tela默认default.txt（实测为LoRAs none、steps=25的无加速基础渲染）。按第2步计算的帧数设置--frames，并统一传--size 1024x576（精确16:9、宽高均为32的倍数），不得省略--size以免继承参考图比例。渲染后须核对tela输出banner显示steps=4，出现steps=25或LoRAs none视为失败需返工。
    5.segment-video-make-qa审核片段视频的画面内容、与提示词及参考图的一致性、片段完整性及时长是否符合计算值，并对照bible核对人物外貌/服装、场景布局、人物相对位置是否与前序镜头连续；不符合则打回重制。
    6.将片段视频保存到本项目的 <项目素材目录>/output 文件夹，名字为：segment-index，并将index+1，进行下一轮循环。

14.你来将所有segment视频片段合并成一条完整的视频（用scripts/pipe.py批量校验、scripts/overview.py生成成片总览图）。

15.成片级审核（不可跳过）：合片后审核成片总览图与完整视频，做跨镜头把关——人物一致性、空间连续性、道具跨镜状态、剧情流畅性、整体风格；单镜头QA无法发现跨镜漂移，必须靠成片审核兜底。发现问题定位到具体镜头打回重做，重新合片并复审，直到成片通过。