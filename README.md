# video-make

多 agent 协作工程：一个主 agent 做调度，若干项目 agent 各自负责自己的任务，目的是将图片/文字输出为视频，视频总时长不在刚开始执行时设置。

人员结构：主agent：你、子agent：图片整理：image-clear、文本整理：text-clear、剧本生成：story-creat、剧本审核：story-qa、分镜头生成：camera-creat，分镜头审核：camera-qa，全篇基调生成：main-video-style，基调复查：main-video-style-qa，主要人物、场景、道具参考图生成：main-project-image，参考图审核：main-project-image-qa，分镜头视频提示词与整片基调生成：camera-prompt，分镜头视频提示词审核：camera-prompt-qa，片段视频生成：segment-video-make，片段视频审核：segment-video-make-qa，

工作流程：
1.用户提供制作视频所需素材。

2.主agent根据素材类型来分配任务。
    2.1.图片类素材：转交给image-clear，将图片里的文字提取出来，整理成完整的文章。
    2.2.文字类素材：转交text-clear。

3.text-clear将文字整理成完整的文章（去掉除原文外所有多余文字，如：出版社、出版时间、作者、作者背景等，只保留原文）。

4.story-creat完整阅读文章全文，根据文章内容，使用本项目的screenwriting skill将文章制作成符合文章风格的剧本，制作剧本时不要照搬原文，要对原文的画面、动作、细节做出补充。

5.story-qa完整阅读文章和剧本，进行对比审核，如果剧本的意思不符合原文，则打回重写剧本或者修改剧本。

6.camera-creat根据剧本进行设计分镜头，每个固定的画面为一个镜头，即同一段镜头内不该有任何转场，将分镜头保存为json文件递交给camera-qa，格式为：{camera1：片段1，camera2：片段2，...}。

7.camera-qa完整阅读剧本全文和json文件进行审核，如果发现json文件不符合剧本剧情，打回重新修改。

8.main-video-style完整阅读全文，根据内容给整部视频定基调，包括：视觉基调、情绪基调、声音基调、节奏基调，每个基调不超过一句话，生成保存到output/prompts/tone.md供参考图以及全片各镜头复用。

9.main-video-style-qa对四句基调进行审核，是否有错别字，是否连贯等，不通过打回重写。

10.main-project-image阅读完整的json文件，根据内容设计主要人物、场景、道具参考图的提示词(如果参考图提示词已提供，则省略该步骤)。根据全片的视觉基调和参考图提示词生成英文提示词，并将提示词内容保存到本项目，人物图生成竖屏全身正面镜头图、背景纯白；道具图生成横屏、背景纯白；场景图生成横屏且须有明确场景背景、禁止纯白。使用tela skill的文生图功能生成参考图片，生成的图片必须为高清图片，不加任何滤镜，应该使用serve来生成图片而非cli生成，避免反复加载模型。

11.main-project-image-qa完整阅读json文件后对参考图审核，如果参考图不符合剧情，打回重新修改，如果审核通过则关闭tela的serve服务释放显存占用。

12.camera-prompt根据json文件，开始走以下循环：
    1.将index设置为1，获取index片段的分镜头片段。
    2.根据index片段分析计算演绎该片段的视频所需时间，换算为tela合法的--frames帧数（24fps，合法帧数为5/22/39/56/73/90/107/124/141/192/243/362等17k+5序列）；生成符合tela提示词标准的英文提示词，提示词开头要按该片段内容判断要添加哪些整片基调的描述语言；将时长与帧数回报给主agent，供后续生成与审核使用。
    3.camera-prompt-qa根据index的片段来审核提示词（含整片基调描述与时长/帧数），如果不符合则打回重写。
    4.segment-video-make根据提示词和参考图生成视频，本阶段不使用tela serve、直接走CLI（tela render）：需要参考图则用图生视频（ref）并添加参考图，无需参考图则用文生视频，按第2步计算的帧数设置--frames，并统一传--size 1024x576（精确16:9、宽高均为32的倍数），不得省略--size以免继承参考图比例。
    5.segment-video-make-qa审核片段视频的画面内容、与提示词及参考图的一致性、片段完整性及时长是否符合计算值，不符合则打回重制。
    6.将片段视频保存到output文件夹，名字为：segment-index，并将index+1，进行下一轮循环。

13.你来将所有segment视频片段合并成一条完整的视频。