"""英语 3–6 年级底层题库扩容数据（地图、专项、知识对战三端同步生效）。"""
from __future__ import annotations

from typing import Any

# (text, options, correct_index, explanation)
_GRAMMAR_BY_GRADE: dict[int, list[tuple[str, list[str], int, str]]] = {
    3: [
        ("选择正确的词填空：This ___ my red pencil box.", ["is", "are", "am", "be"], 0, "This 为单数指示代词，搭配 is。"),
        ("选择正确的词填空：I ___ a new schoolbag.", ["have", "has", "is", "are"], 0, "第一人称 I 搭配动词原形 have。"),
        ("选择正确的词填空：How many ___ do you see?", ["birds", "bird", "a bird", "the bird"], 0, "How many 后接可数名词复数 birds。"),
        ("选择正确的词填空：Look ___ the cute panda!", ["at", "in", "on", "to"], 0, "固定搭配 look at 表示“看……”。"),
        ("选择正确的词填空：She ___ my good friend.", ["is", "am", "are", "be"], 0, "第三人称单数 She 搭配 is。"),
        ("选择正确的词填空：Can I have ___ water, please?", ["some", "a", "an", "many"], 0, "water 是不可数名词，礼貌请求可用 some。"),
        ("选择正确的词填空：___ you like bananas?", ["Do", "Are", "Is", "Does"], 0, "主语为 you，一般疑问句用助动词 Do。"),
        ("选择正确的词填空：The cat is ___ the chair.", ["under", "at", "with", "for"], 0, "under the chair 表示“在椅子下面”。"),
        ("选择正确的词填空：It ___ a long tail.", ["has", "have", "is", "are"], 0, "It 为第三人称单数，表示“有”用 has。"),
        ("选择正确的词填空：Nice ___ meet you!", ["to", "too", "two", "at"], 0, "固定表达 Nice to meet you!"),
        ("选择正确的词填空：I'm ___ China.", ["from", "on", "under", "at"], 0, "be from 表示“来自……”。"),
        ("选择正确的词填空：Open ___ English book.", ["your", "you", "yours", "he"], 0, "名词 book 前用形容词性物主代词 your。"),
        ("选择正确的词填空：Let's ___ to school together.", ["go", "goes", "going", "to go"], 0, "Let's 后接动词原形 go。"),
        ("选择正确的词填空：My ruler is ___ and blue.", ["long", "tall", "fat", "old"], 0, "形容尺子用 long（长的）。"),
        ("选择正确的词填空：___ is that man? He is my father.", ["Who", "What", "Where", "How"], 0, "询问“谁”用疑问词 Who。"),
        ("选择正确的词填空：I have ___ orange and two pears.", ["an", "a", "some", "the"], 0, "orange 以元音音素开头，用不定冠词 an。"),
        ("选择正确的词填空：How old ___ your little sister?", ["is", "are", "am", "do"], 0, "your little sister 为单数，搭配 is。"),
        ("选择正确的词填空：Touch your ___ and smile.", ["nose", "pen", "desk", "bag"], 0, "身体部位用 nose（鼻子）。"),
        ("选择正确的词填空：I'd like some bread and ___.", ["milk", "milks", "a milk", "an milk"], 0, "milk 为不可数名词，不加 s。"),
        ("选择正确的词填空：Where ___ my blue cap?", ["is", "are", "am", "be"], 0, "my blue cap 为单数，搭配 is。"),
    ],
    4: [
        ("选择正确的词填空：There ___ forty desks in our classroom.", ["are", "is", "am", "be"], 0, "forty desks 为复数，There be 用 are。"),
        ("选择正确的词填空：It's time ___ English class.", ["for", "to", "in", "on"], 0, "It's time for + 名词短语。"),
        ("选择正确的词填空：It's time ___ get up now.", ["to", "for", "at", "in"], 0, "It's time to + 动词原形。"),
        ("选择正确的词填空：What's the weather ___ in Beijing today?", ["like", "look", "is", "does"], 0, "询问天气固定句型 What's the weather like...?"),
        ("选择正确的词填空：The library is on the ___ floor.", ["second", "two", "twice", "twelve"], 0, "表示楼层用序数词 second。"),
        ("选择正确的词填空：Whose coat is this? It's ___.", ["mine", "my", "I", "me"], 0, "句末无名词，用名词性物主代词 mine。"),
        ("选择正确的词填空：These ___ are very sweet and red.", ["tomatoes", "tomato", "tomatos", "a tomato"], 0, "tomato 复数加 -es 为 tomatoes。"),
        ("选择正确的词填空：How much ___ this pair of shoes?", ["is", "are", "am", "do"], 0, "a pair of 作主语时谓语用单数 is。"),
        ("选择正确的词填空：Can I try them ___?", ["on", "in", "at", "to"], 0, "try on 表示“试穿”。"),
        ("选择正确的词填空：My uncle is a ___. He works on a farm.", ["farmer", "doctor", "driver", "cook"], 0, "在农场工作的是 farmer（农民）。"),
        ("选择正确的词填空：Would you like some ___ for dinner?", ["soup", "soups", "a soup", "an soup"], 0, "soup 是不可数名词。"),
        ("选择正确的词填空：Turn ___ the light, please. It's dark.", ["on", "off", "up", "in"], 0, "天黑了需要开灯，用 turn on。"),
        ("选择正确的词填空：Are those ___ on the hill?", ["sheep", "sheeps", "a sheep", "sheepes"], 0, "sheep 单复数同形。"),
        ("选择正确的词填空：He ___ glasses and blue shoes.", ["has", "have", "is", "are"], 0, "第三人称单数 He 搭配 has。"),
        ("选择正确的词填空：The sunglasses are too ___. I can't buy them.", ["expensive", "cheap", "short", "thin"], 0, "买不起说明太贵了，用 expensive。"),
        ("选择正确的词填空：Go to the ___ and read a storybook.", ["library", "kitchen", "bathroom", "garden"], 0, "看故事书应去 library（图书馆）。"),
        ("选择正确的词填空：It's ___ outside. Take your umbrella.", ["rainy", "sunny", "warm", "dry"], 0, "带雨伞说明外面下雨，用 rainy。"),
        ("选择正确的词填空：Pass ___ the spoon and chopsticks, please.", ["me", "I", "my", "mine"], 0, "动词 pass 后接宾格代词 me。"),
        ("选择正确的词填空：Do you have ___ art room in your school?", ["an", "a", "some", "any"], 0, "art 以元音音素开头，用 an。"),
        ("选择正确的词填空：Dinner ___ ready! Help yourself.", ["is", "are", "am", "be"], 0, "Dinner 为不可数/单数概念，用 is。"),
    ],
    5: [
        ("选择正确的词填空：What do you have ___ Wednesdays?", ["on", "in", "at", "for"], 0, "星期几前用介词 on。"),
        ("选择正确的词填空：She can ___ the pipa very well.", ["play", "plays", "playing", "to play"], 0, "情态动词 can 后接动词原形。"),
        ("选择正确的词填空：There is a bridge ___ the river.", ["over", "in", "at", "under"], 0, "桥在河上方用 over。"),
        ("选择正确的词填空：My birthday is ___ October 1st.", ["on", "in", "at", "to"], 0, "具体某一天前用 on。"),
        ("选择正确的词填空：Look! The monkeys are ___ trees.", ["climbing", "climb", "climbs", "climbed"], 0, "Look! 提示现在进行时 be + doing。"),
        ("选择正确的词填空：Which season do you like ___?", ["best", "good", "well", "better"], 0, "四季中“最喜欢”用最高级 best。"),
    ],
    6: [
        ("选择正确的词填空：I am 4 cm ___ than my cousin.", ["taller", "tall", "tallest", "more tall"], 0, "than 提示使用比较级 taller。"),
        ("选择正确的词填空：He ___ to the science museum yesterday.", ["went", "goes", "go", "going"], 0, "yesterday 提示一般过去时 went。"),
        ("选择正确的词填空：How ___ your weekend? It was great.", ["was", "is", "were", "are"], 0, "由答句 was 可知用过去式 was。"),
        ("选择正确的词填空：Did you ___ a film last night?", ["see", "saw", "seeing", "sees"], 0, "助动词 Did 后接动词原形 see。"),
        ("选择正确的词填空：She is going to ___ her grandparents tomorrow.", ["visit", "visited", "visiting", "visits"], 0, "be going to 后接动词原形 visit。"),
        ("选择正确的词填空：There ___ no gym in my school ten years ago.", ["was", "is", "were", "are"], 0, "ten years ago 提示过去时，gym 为单数用 was。"),
        ("选择正确的词填空：My father usually goes to work ___ subway.", ["by", "on", "in", "with"], 0, "by subway 表示“乘地铁”。"),
        ("选择正确的词填空：Don't go at the ___ light!", ["red", "green", "white", "blue"], 0, "红灯停，Don't go at the red light。"),
        ("选择正确的词填空：Turn left ___ the bookstore.", ["at", "in", "on", "to"], 0, "在某地点转弯用介词 at。"),
        ("选择正确的词填空：What does your aunt ___? She is a pilot.", ["do", "does", "doing", "did"], 0, "助动词 does 后接动词原形 do。"),
        ("选择正确的词填空：He likes ___ word puzzles after school.", ["doing", "do", "does", "did"], 0, "like doing sth. 表示习惯性爱好。"),
        ("选择正确的词填空：The elephant is much ___ than the rabbit.", ["heavier", "heavy", "heaviest", "more heavy"], 0, "than 提示比较级，heavy 变 y 为 i 加 er。"),
        ("选择正确的词填空：We ___ fresh food and took pictures in Sanya.", ["ate", "eat", "eats", "eating"], 0, "与 took 并列，用过去式 ate。"),
        ("选择正确的词填空：You should ___ a deep breath when you are angry.", ["take", "takes", "taking", "took"], 0, "情态动词 should 后接动词原形 take。"),
        ("选择正确的词填空：Before, I ___ quiet. Now, I am very active.", ["was", "am", "were", "is"], 0, "Before 提示过去时，I 搭配 was。"),
        ("选择正确的词填空：How ___ do you weigh? I'm 46 kilograms.", ["heavy", "tall", "long", "old"], 0, "询问体重用 How heavy。"),
        ("选择正确的词填空：She couldn't ___ her bike well two years ago.", ["ride", "rode", "riding", "rides"], 0, "couldn't 后接动词原形 ride。"),
        ("选择正确的词填空：I'm afraid ___ the big dog.", ["of", "at", "in", "with"], 0, "固定搭配 be afraid of（害怕……）。"),
        ("选择正确的词填空：My brother studies ___ than before.", ["harder", "hard", "hardest", "more hard"], 0, "than before 提示比较级 harder。"),
        ("选择正确的词填空：They ___ badminton in the park last Sunday.", ["played", "play", "plays", "playing"], 0, "last Sunday 提示一般过去时 played。"),
    ],
}

# (audio_text, question_text, options, correct_index, explanation)
_LISTEN_BY_GRADE: dict[int, list[tuple[str, str, list[str], int, str]]] = {
    3: [
        ("Open your pencil box.", "听音选出句子中提到的文具：", ["pencil box", "eraser", "crayon", "ruler"], 0, "朗读句子包含 pencil box（铅笔盒）。"),
        ("I see a yellow duck.", "听音选出听到的动物：", ["duck", "dog", "bear", "tiger"], 0, "朗读句子包含 duck（鸭子）。"),
        ("Have some juice, please.", "听音选出听到的饮品：", ["juice", "milk", "water", "tea"], 0, "朗读句子包含 juice（果汁）。"),
        ("My brother is six years old.", "听音选出听到的数字：", ["six", "seven", "eight", "nine"], 0, "朗读句子包含 six（六）。"),
        ("The giraffe is so tall.", "听音选出形容长颈鹿的词：", ["tall", "short", "fat", "small"], 0, "朗读句子包含 tall（高的）。"),
        ("Put your book on the desk.", "听音选出书本摆放的位置：", ["on the desk", "in the bag", "under the chair", "on the bed"], 0, "朗读句子包含 on the desk。"),
        ("I like sweet grapes.", "听音选出听到的水果：", ["grapes", "apples", "pears", "oranges"], 0, "朗读句子包含 grapes（葡萄）。"),
        ("Show me your red crayon.", "听音选出听到的颜色：", ["red", "green", "brown", "black"], 0, "朗读句子包含 red（红色）。"),
        ("This is my grandfather.", "听音选出听到的家庭成员：", ["grandfather", "grandmother", "mother", "sister"], 0, "朗读句子包含 grandfather（爷爷）。"),
        ("Count from eleven to fifteen.", "听音选出起始数字：", ["eleven", "twelve", "thirteen", "fourteen"], 0, "朗读句子从 eleven 开始。"),
        ("Wave your arms.", "听音选出听到的身体部位：", ["arms", "legs", "ears", "eyes"], 0, "朗读句子包含 arms（手臂）。"),
        ("Look at the black and white panda.", "听音选出听到的动物：", ["panda", "monkey", "elephant", "bird"], 0, "朗读句子包含 panda（熊猫）。"),
    ],
    4: [
        ("Clean the blackboard, please.", "听音选出需要清洁的物品：", ["blackboard", "window", "door", "fan"], 0, "朗读句子包含 blackboard（黑板）。"),
        ("My schoolbag is heavy.", "听音选出形容书包的词：", ["heavy", "light", "new", "small"], 0, "朗读句子包含 heavy（重的）。"),
        ("It's seven thirty. Time for breakfast.", "听音选出听到的时间：", ["7:30", "6:30", "7:15", "8:30"], 0, "seven thirty 即 7:30。"),
        ("It is windy and cool today.", "听音选出今天的天气：", ["windy and cool", "sunny and hot", "snowy and cold", "rainy and warm"], 0, "朗读句子包含 windy and cool。"),
        ("The computer room is next to the music room.", "听音选出电脑教室旁边的房间：", ["music room", "art room", "teachers' office", "gym"], 0, "朗读句子包含 next to the music room。"),
        ("I'd like some beef and noodles.", "听音选出听到的食物：", ["beef and noodles", "fish and rice", "chicken and soup", "bread and eggs"], 0, "朗读句子包含 beef and noodles。"),
        ("Those green beans are so long.", "听音选出听到的蔬菜：", ["green beans", "carrots", "potatoes", "onions"], 0, "朗读句子包含 green beans（四季豆）。"),
        ("The pretty dress is eighty yuan.", "听音选出连衣裙的价格：", ["80 yuan", "18 yuan", "88 yuan", "60 yuan"], 0, "eighty yuan 即 80 元。"),
        ("My cousin is a friendly nurse.", "听音选出表姐的职业：", ["nurse", "doctor", "teacher", "driver"], 0, "朗读句子包含 nurse（护士）。"),
        ("Put away your sweater and socks.", "听音选出要收好的衣物：", ["sweater and socks", "coat and hat", "shirt and pants", "jacket and scarf"], 0, "朗读句子包含 sweater and socks。"),
        ("The keys are near the phone.", "听音选出钥匙的位置：", ["near the phone", "on the sofa", "in the fridge", "under the table"], 0, "朗读句子包含 near the phone。"),
        ("We have a PE class on the playground.", "听音选出上课的地点：", ["playground", "classroom", "library", "garden"], 0, "朗读句子包含 playground（操场）。"),
    ],
    5: [
        ("I often wash my clothes on Saturdays.", "听音选出周六常做的事：", ["wash my clothes", "do homework", "watch TV", "play football"], 0, "朗读句子包含 wash my clothes。"),
        ("There is a forest behind the village.", "听音选出村庄后面的景物：", ["forest", "lake", "river", "mountain"], 0, "朗读句子包含 forest（森林）。"),
        ("My favourite food is fresh salad.", "听音选出最喜欢的食物：", ["salad", "sandwich", "hamburger", "ice cream"], 0, "朗读句子包含 salad。"),
        ("Tree Planting Day is in March.", "听音选出植树节所在的月份：", ["March", "April", "May", "June"], 0, "朗读句子包含 March（三月）。"),
    ],
    6: [
        ("Go straight and turn right at the hospital.", "听音选出右转的地标：", ["hospital", "cinema", "post office", "museum"], 0, "朗读句子包含 at the hospital。"),
        ("We went to Turpan by plane.", "听音选出出行交通方式：", ["by plane", "by train", "by ship", "by bus"], 0, "朗读句子包含 by plane（乘飞机）。"),
        ("My uncle is a fisherman at sea.", "听音选出叔叔的职业：", ["fisherman", "scientist", "coach", "postman"], 0, "朗读句子包含 fisherman（渔民）。"),
        ("I stayed at home and cleaned my room.", "听音选出周末做的事：", ["cleaned my room", "went camping", "rode a horse", "went fishing"], 0, "朗读句子包含 cleaned my room。"),
        ("He is taller and stronger than me.", "听音选出描述他的比较级：", ["taller and stronger", "shorter and thinner", "older and heavier", "younger and smarter"], 0, "朗读句子包含 taller and stronger。"),
        ("Slow down and stop at a yellow light.", "听音选出对应的信号灯：", ["yellow light", "red light", "green light", "blue light"], 0, "朗读句子包含 yellow light。"),
        ("She wants to be a head teacher.", "听音选出她的理想职业：", ["head teacher", "police officer", "factory worker", "businesswoman"], 0, "朗读句子包含 head teacher（校长）。"),
        ("There was no dining hall five years ago.", "听音选出五年前没有的设施：", ["dining hall", "grass", "gym", "library"], 0, "朗读句子包含 dining hall（食堂）。"),
        ("We bought some gifts for our friends.", "听音选出他们买的物品：", ["gifts", "books", "shoes", "flowers"], 0, "朗读句子包含 gifts（礼物）。"),
        ("You should wear warm clothes today.", "听音选出听到的建议：", ["wear warm clothes", "do more exercise", "see a doctor", "count to ten"], 0, "朗读句子包含 wear warm clothes。"),
        ("He hurt his foot during the race.", "听音选出受伤的部位：", ["foot", "hand", "arm", "leg"], 0, "朗读句子包含 foot（脚）。"),
        ("I am going to take a trip next week.", "听音选出下周的计划：", ["take a trip", "visit my aunt", "see a film", "buy a dictionary"], 0, "朗读句子包含 take a trip（去旅行）。"),
    ],
}

# (audio_text, statement, is_true, explanation)
_LISTEN_TF_BY_GRADE: dict[int, list[tuple[str, str, bool, str]]] = {
    3: [
        ("I have a blue ruler.", "听音判断：我有一把蓝色的尺子。", True, "blue ruler 即蓝色的尺子，与句子一致。"),
        ("The dog is under the desk.", "听音判断：小狗在桌子上。", False, "under the desk 是“在桌子下面”，不是上面。"),
        ("She likes apples and pears.", "听音判断：她喜欢苹果和梨。", True, "apples and pears 与中文一致。"),
        ("I'm nine years old.", "听音判断：我今年八岁了。", False, "nine 是九，不是八。"),
        ("Look at the fat pig.", "听音判断：看那只胖胖的小猪。", True, "fat pig 即胖猪，一致。"),
        ("This is my white cat.", "听音判断：这是一只黑色的猫。", False, "white 是白色，不是黑色。"),
    ],
    4: [
        ("It's sunny and warm in Kunming.", "听音判断：昆明今天晴朗又温暖。", True, "sunny and warm 与中文一致。"),
        ("The art room is on the first floor.", "听音判断：美术教室在二楼。", False, "first floor 是一楼，不是二楼。"),
        ("Those horses are eating grass.", "听音判断：那些马正在吃草。", True, "horses eating grass 与中文一致。"),
        ("The jacket is too small for me.", "听音判断：这件夹克对我来说太大了。", False, "too small 是太小，不是太大。"),
        ("My father is a tall doctor.", "听音判断：我的爸爸是一位高个子医生。", True, "tall doctor 与中文一致。"),
        ("It's nine o'clock. Time for bed.", "听音判断：现在十点了，该睡觉了。", False, "nine o'clock 是九点。"),
    ],
    5: [
        ("We have maths and art on Fridays.", "听音判断：我们周五有数学课和美术课。", True, "maths and art on Fridays 与中文一致。"),
        ("The water bottle is behind the computer.", "听音判断：水瓶在电脑前面。", False, "behind 是“在……后面”。"),
    ],
    6: [
        ("He went swimming last Saturday.", "听音判断：他上周六去游泳了。", True, "went swimming last Saturday 一致。"),
        ("My school is far from the park.", "听音判断：我的学校离公园很近。", False, "far from 是“离……很远”。"),
        ("She is heavier than her sister.", "听音判断：她比妹妹重。", True, "heavier than her sister 一致。"),
        ("They came to school by bike.", "听音判断：他们坐公交车来学校。", False, "by bike 是骑自行车。"),
        ("I read a comic book yesterday.", "听音判断：我昨天看了一本漫画书。", True, "read a comic book yesterday 一致。"),
        ("There are many tall buildings now.", "听音判断：现在没有高楼大厦。", False, "many tall buildings 表示有很多高楼。"),
    ],
}

# (text, answer, acceptable, explanation)
_SPELL_BY_GRADE: dict[int, list[tuple[str, str, list[str], str]]] = {
    3: [
        ("根据中文提示拼写单词：铅笔（p _ _ _ _ _）", "pencil", ["pencil"], "pencil 意为“铅笔”。"),
        ("根据中文提示拼写单词：老虎（t _ _ _ _）", "tiger", ["tiger"], "tiger 意为“老虎”。"),
        ("根据中文提示拼写单词：苹果（a _ _ _ _）", "apple", ["apple"], "apple 意为“苹果”。"),
        ("根据中文提示拼写单词：绿色（g _ _ _ _）", "green", ["green"], "green 意为“绿色”。"),
        ("根据中文提示拼写单词：书包（b _ _）", "bag", ["bag"], "bag 意为“包/书包”。"),
        ("根据中文提示拼写单词：水（w _ _ _ _）", "water", ["water"], "water 意为“水”。"),
        ("根据中文提示拼写单词：十二（t _ _ _ _ _）", "twelve", ["twelve"], "twelve 意为“十二”。"),
        ("根据中文提示拼写单词：猴子（m _ _ _ _ _）", "monkey", ["monkey"], "monkey 意为“猴子”。"),
        ("根据中文提示拼写单词：椅子（c _ _ _ _）", "chair", ["chair"], "chair 意为“椅子”。"),
        ("根据中文提示拼写单词：牛奶（m _ _ _）", "milk", ["milk"], "milk 意为“牛奶”。"),
        ("根据中文提示拼写单词：妈妈（m _ _ _ _ _）", "mother", ["mother"], "mother 意为“妈妈”。"),
        ("根据中文提示拼写单词：小船（b _ _ _）", "boat", ["boat"], "boat 意为“小船”。"),
    ],
    4: [
        ("根据中文提示拼写单词：窗户（w _ _ _ _ _）", "window", ["window"], "window 意为“窗户”。"),
        ("根据中文提示拼写单词：午餐（l _ _ _ _）", "lunch", ["lunch"], "lunch 意为“午餐”。"),
        ("根据中文提示拼写单词：下雪的（s _ _ _ _）", "snowy", ["snowy"], "snowy 意为“下雪的”。"),
        ("根据中文提示拼写单词：厨房（k _ _ _ _ _ _）", "kitchen", ["kitchen"], "kitchen 意为“厨房”。"),
        ("根据中文提示拼写单词：毛衣（s _ _ _ _ _ _）", "sweater", ["sweater"], "sweater 意为“毛衣”。"),
        ("根据中文提示拼写单词：胡萝卜（c _ _ _ _ _）", "carrot", ["carrot"], "carrot 意为“胡萝卜”。"),
        ("根据中文提示拼写单词：便宜的（c _ _ _ _）", "cheap", ["cheap"], "cheap 意为“便宜的”。"),
        ("根据中文提示拼写单词：医生（d _ _ _ _ _）", "doctor", ["doctor"], "doctor 意为“医生”。"),
        ("根据中文提示拼写单词：图书馆（l _ _ _ _ _ _）", "library", ["library"], "library 意为“图书馆”。"),
        ("根据中文提示拼写单词：早餐（b _ _ _ _ _ _ _ _）", "breakfast", ["breakfast"], "breakfast 意为“早餐”。"),
        ("根据中文提示拼写单词：多云的（c _ _ _ _ _）", "cloudy", ["cloudy"], "cloudy 意为“多云的”。"),
        ("根据中文提示拼写单词：夹克衫（j _ _ _ _ _）", "jacket", ["jacket"], "jacket 意为“夹克衫”。"),
    ],
    5: [
        ("根据中文提示拼写单词：礼貌的（p _ _ _ _ _）", "polite", ["polite"], "polite 意为“有礼貌的”。"),
        ("根据中文提示拼写单词：星期二（T _ _ _ _ _ _）", "Tuesday", ["Tuesday", "tuesday"], "Tuesday 意为“星期二”。"),
        ("根据中文提示拼写单词：桥（b _ _ _ _ _）", "bridge", ["bridge"], "bridge 意为“桥”。"),
        ("根据中文提示拼写单词：秋天（a _ _ _ _ _）", "autumn", ["autumn"], "autumn 意为“秋天”。"),
    ],
    6: [
        ("根据中文提示拼写单词：地铁（s _ _ _ _ _）", "subway", ["subway"], "subway 意为“地铁”。"),
        ("根据中文提示拼写单词：医院（h _ _ _ _ _ _ _）", "hospital", ["hospital"], "hospital 意为“医院”。"),
        ("根据中文提示拼写单词：字典（d _ _ _ _ _ _ _ _ _）", "dictionary", ["dictionary"], "dictionary 意为“字典”。"),
        ("根据中文提示拼写单词：科学家（s _ _ _ _ _ _ _ _）", "scientist", ["scientist"], "scientist 意为“科学家”。"),
        ("根据中文提示拼写单词：生气的（a _ _ _ _）", "angry", ["angry"], "angry 意为“生气的”。"),
        ("根据中文提示拼写单词：昨天（y _ _ _ _ _ _ _ _）", "yesterday", ["yesterday"], "yesterday 意为“昨天”。"),
        ("根据中文提示拼写单词：更高的（t _ _ _ _ _）", "taller", ["taller"], "taller 意为“更高的”。"),
        ("根据中文提示拼写单词：博物馆（m _ _ _ _ _）", "museum", ["museum"], "museum 意为“博物馆”。"),
        ("根据中文提示拼写单词：飞行员（p _ _ _ _）", "pilot", ["pilot"], "pilot 意为“飞行员”。"),
        ("根据中文提示拼写单词：羽毛球（b _ _ _ _ _ _ _ _）", "badminton", ["badminton"], "badminton 意为“羽毛球”。"),
        ("根据中文提示拼写单词：礼物（g _ _ _）", "gift", ["gift"], "gift 意为“礼物”。"),
        ("根据中文提示拼写单词：草坪（g _ _ _ _）", "grass", ["grass"], "grass 意为“草/草坪”。"),
    ],
}

# (passage, question, options, correct_index, explanation)
_READING_BY_GRADE: dict[int, list[tuple[str, str, list[str], int, str]]] = {
    3: [
        ("Hi, I'm Tom. I'm nine years old. I have a cute dog. It is brown and white. It likes milk.",
         "阅读短文：What colour is Tom's dog?", ["Brown and white", "Black and white", "Yellow", "Red"], 0, "短文明确提到 It is brown and white."),
        ("Hello, I'm Lucy. Look at my desk. I have three books, two pencils and a green ruler on it.",
         "阅读短文：How many pencils does Lucy have?", ["Two", "Three", "Four", "One"], 0, "短文提到 two pencils。"),
        ("Today is Sunday. Lily goes to the zoo with her mum. They see a tall giraffe and five monkeys.",
         "阅读短文：Where does Lily go on Sunday?", ["The zoo", "The school", "The park", "The shop"], 0, "短文提到 Lily goes to the zoo."),
        ("I'm Sam. I like apples and oranges. I don't like bananas. My sister Amy likes grapes.",
         "阅读短文：What fruit does Amy like?", ["Grapes", "Apples", "Bananas", "Oranges"], 0, "短文最后一句说 Amy likes grapes."),
        ("This is my family. My father is tall. My mother is thin. My little brother is only four.",
         "阅读短文：How old is the little brother?", ["Four", "Five", "Six", "Three"], 0, "短文提到 is only four."),
        ("I have a new toy car. It is red. It is under my chair now. I play with it after school.",
         "阅读短文：Where is the red toy car?", ["Under the chair", "On the bed", "In the box", "On the desk"], 0, "短文提到 It is under my chair now."),
        ("My name is Jack. I'm from Canada. I have a big red schoolbag. There is a blue pencil box in it.",
         "阅读短文：Where is Jack from?", ["Canada", "China", "UK", "USA"], 0, "短文提到 I'm from Canada."),
        ("Good morning! I'd like an egg, some bread and a glass of milk for breakfast.",
         "阅读短文：What does the writer want to drink?", ["Milk", "Juice", "Water", "Tea"], 0, "短文提到 a glass of milk。"),
        ("Look at the elephant! It has a long nose and two big ears. Its tail is short.",
         "阅读短文：What is short on the elephant?", ["Its tail", "Its nose", "Its ears", "Its legs"], 0, "短文提到 Its tail is short."),
        ("I have fourteen crayons. My friend Mike gives me two more. Now I have sixteen crayons.",
         "阅读短文：How many crayons does the writer have now?", ["Sixteen", "Fourteen", "Twelve", "Eighteen"], 0, "短文提到 Now I have sixteen crayons."),
    ],
    4: [
        ("Welcome to our school! We have a big playground. The library is on the second floor. We read books there.",
         "阅读短文：Which floor is the library on?", ["The second floor", "The first floor", "The third floor", "The fourth floor"], 0, "短文提到 on the second floor."),
        ("It's 6:30 a.m. in London. It's rainy and cool. In Sydney, it is sunny and hot. People can swim outside.",
         "阅读短文：What's the weather like in Sydney?", ["Sunny and hot", "Rainy and cool", "Windy and cold", "Snowy"], 0, "短文提到 In Sydney, it is sunny and hot."),
        ("My uncle has a big farm. There are twenty hens, ten cows and fifteen sheep on the farm.",
         "阅读短文：How many sheep are on the farm?", ["Fifteen", "Twenty", "Ten", "Twelve"], 0, "短文提到 fifteen sheep。"),
        ("Sarah wants to buy a dress. The red dress is 90 yuan. It's pretty, but it's too expensive. She buys the yellow one for 50 yuan.",
         "阅读短文：Which dress does Sarah buy?", ["The yellow one", "The red one", "The blue one", "Both dresses"], 0, "短文提到 She buys the yellow one for 50 yuan."),
        ("In my bedroom, there is a bed, a desk and a chair. My blue glasses are on the desk, and my schoolbag is on the chair.",
         "阅读短文：Where are the blue glasses?", ["On the desk", "On the bed", "On the chair", "Under the desk"], 0, "短文提到 My blue glasses are on the desk."),
        ("Meet my family! My dad is a cook. He makes yummy food. My mum is a teacher. She teaches English.",
         "阅读短文：What is the dad's job?", ["A cook", "A teacher", "A doctor", "A driver"], 0, "短文提到 My dad is a cook."),
        ("It's 4:00 p.m. School is over. John and Mike go to the playground to play football. They go home at 5:00.",
         "阅读短文：What do John and Mike do at 4:00 p.m.?", ["Play football", "Have class", "Eat dinner", "Go home"], 0, "短文提到 go to the playground to play football."),
        ("Today is cold and snowy. Mum says, 'Put on your warm coat and gloves before you go out to make a snowman.'",
         "阅读短文：What does the writer want to do outside?", ["Make a snowman", "Swim", "Fly a kite", "Pick apples"], 0, "短文提到 to make a snowman."),
        ("Look at the vegetable garden! These are green beans and carrots. Those are red tomatoes. I love carrots best.",
         "阅读短文：Which vegetable does the writer love best?", ["Carrots", "Tomatoes", "Green beans", "Potatoes"], 0, "短文提到 I love carrots best."),
        ("Dinner is ready! We have fish, soup and rice. Dad uses chopsticks, and my little sister uses a spoon.",
         "阅读短文：What does the little sister use for dinner?", ["A spoon", "Chopsticks", "A fork", "A knife"], 0, "短文提到 my little sister uses a spoon."),
    ],
    5: [
        ("I like autumn best because the leaves are golden and the weather is cool. I often pick apples with my family.",
         "阅读短文：Why does the writer like autumn best?", ["Golden leaves and cool weather", "It is snowy", "He can swim", "It is hot"], 0, "短文提到 leaves are golden and the weather is cool."),
        ("Our new art teacher is Miss White. She is kind and funny. We have art class on Tuesdays and Thursdays.",
         "阅读短文：What is Miss White like?", ["Kind and funny", "Strict and old", "Quiet and shy", "Tall and strict"], 0, "短文提到 She is kind and funny."),
    ],
    6: [
        ("Last weekend, Chen Jie visited her grandparents in the countryside. She picked fresh strawberries and took many photos.",
         "阅读短文：What did Chen Jie do in the countryside?", ["Picked strawberries and took photos", "Went swimming", "Saw a film", "Bought books"], 0, "短文提到 She picked fresh strawberries and took many photos."),
        ("Mike is 1.62 metres tall. Wu Binbin is 1.64 metres tall. Mike is 48 kg, and Wu Binbin is 46 kg.",
         "阅读短文：Who is taller?", ["Wu Binbin", "Mike", "They are the same", "We don't know"], 0, "Wu Binbin 1.64m > Mike 1.62m。"),
        ("Ten years ago, there was only one small building in our school. Now we have a big gym, a dining hall and a bright library.",
         "阅读短文：What was in the school ten years ago?", ["One small building", "A big gym", "A dining hall", "A bright library"], 0, "短文提到 there was only one small building."),
        ("Tomorrow is Saturday. Amy is going to the bookstore by bus. She wants to buy a new English dictionary.",
         "阅读短文：How is Amy going to the bookstore?", ["By bus", "By bike", "On foot", "By subway"], 0, "短文提到 by bus。"),
        ("My pen pal Peter lives in New Zealand. He likes doing kung fu and playing football. He studies Chinese every evening.",
         "阅读短文：What does Peter do every evening?", ["Studies Chinese", "Plays basketball", "Cooks dinner", "Watches TV"], 0, "短文提到 He studies Chinese every evening."),
        ("Oliver feels worried today because his little cat is ill. His mum says they will take the cat to the pet hospital.",
         "阅读短文：Why does Oliver feel worried?", ["His cat is ill", "He lost his pen", "He failed a test", "It is raining"], 0, "短文提到 because his little cat is ill."),
        ("During the winter holiday, John went to Hainan with his parents. He rode a bike by the sea and ate delicious seafood.",
         "阅读短文：Where did John go during the winter holiday?", ["Hainan", "Harbin", "Beijing", "Chengdu"], 0, "短文提到 John went to Hainan."),
        ("To get to the science museum, go straight along Main Street, then turn left at the cinema. It is on your right.",
         "阅读短文：Where should you turn left?", ["At the cinema", "At the hospital", "At the school", "At the park"], 0, "短文提到 turn left at the cinema."),
        ("Sarah's aunt is a scientist. She works at a university. She goes to work by car every day.",
         "阅读短文：Where does Sarah's aunt work?", ["At a university", "At a hospital", "On a boat", "In a factory"], 0, "短文提到 She works at a university."),
        ("Before, Tim couldn't ice-skate at all. He practised every weekend last winter. Now he can skate very fast.",
         "阅读短文：Can Tim ice-skate well now?", ["Yes, he can", "No, he can't", "He never tried", "He doesn't like it"], 0, "短文最后一句说 Now he can skate very fast."),
    ],
}


def expand_english_question_bank(
    question_bank: dict[str, list[dict[str, Any]]],
    nodes_by_grade: dict[int, list[dict[str, Any]]],
) -> None:
    """将 3–6 年级扩容题均衡注入 QUESTION_BANK（按题干去重，幂等）。"""
    existing_stems: set[str] = {
        " ".join(str(q.get("text") or "").split())
        for items in question_bank.values()
        for q in items
    }

    for grade in (3, 4, 5, 6):
        nodes = nodes_by_grade.get(grade) or []
        if not nodes:
            continue
        idx = 0

        def _append(item: dict[str, Any]) -> None:
            nonlocal idx
            stem = " ".join(str(item.get("text") or "").split())
            if not stem or stem in existing_stems:
                return
            node = nodes[idx % len(nodes)]
            idx += 1
            item["nodeKey"] = node["key"]
            item["grade"] = grade
            question_bank.setdefault(node["key"], []).append(item)
            existing_stems.add(stem)

        seq = 1
        for text, options, ci, exp in _GRAMMAR_BY_GRADE.get(grade, []):
            _append({
                "id": f"en-exp-g{grade}-gram-{seq:02d}",
                "questionType": "grammar_choice",
                "typeLabel": "语法句型",
                "level": "foundation" if seq % 2 else "core",
                "levelLabel": "基础" if seq % 2 else "进阶",
                "marks": 5,
                "text": text,
                "options": options,
                "correctIndex": ci,
                "answer": options[ci],
                "explanation": exp,
            })
            seq += 1

        seq = 1
        for audio_text, text, options, ci, exp in _LISTEN_BY_GRADE.get(grade, []):
            _append({
                "id": f"en-exp-g{grade}-lis-{seq:02d}",
                "questionType": "listen_choice",
                "typeLabel": "听音选词",
                "level": "foundation",
                "levelLabel": "基础",
                "marks": 5,
                "text": text,
                "audioText": audio_text,
                "options": options,
                "correctIndex": ci,
                "answer": options[ci],
                "explanation": exp,
            })
            seq += 1

        seq = 1
        for audio_text, text, is_true, exp in _LISTEN_TF_BY_GRADE.get(grade, []):
            ci = 0 if is_true else 1
            _append({
                "id": f"en-exp-g{grade}-tf-{seq:02d}",
                "questionType": "listen_tf",
                "typeLabel": "听音判断",
                "level": "foundation",
                "levelLabel": "基础",
                "marks": 5,
                "text": text,
                "audioText": audio_text,
                "options": ["正确 (T)", "错误 (F)"],
                "correctIndex": ci,
                "answer": "T" if is_true else "F",
                "explanation": exp,
            })
            seq += 1

        seq = 1
        for text, ans, acc, exp in _SPELL_BY_GRADE.get(grade, []):
            _append({
                "id": f"en-exp-g{grade}-sp-{seq:02d}",
                "questionType": "word_spell",
                "typeLabel": "单词拼写",
                "level": "core",
                "levelLabel": "进阶",
                "marks": 6,
                "text": text,
                "answer": ans,
                "acceptableAnswers": acc,
                "explanation": exp,
            })
            seq += 1

        seq = 1
        for passage, text, options, ci, exp in _READING_BY_GRADE.get(grade, []):
            _append({
                "id": f"en-exp-g{grade}-rd-{seq:02d}",
                "questionType": "reading_choice",
                "typeLabel": "微阅读",
                "level": "core",
                "levelLabel": "进阶",
                "marks": 6,
                "passage": passage,
                "text": text,
                "options": options,
                "correctIndex": ci,
                "answer": options[ci],
                "explanation": exp,
            })
            seq += 1
