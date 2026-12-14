# ASR benchmark: kathbath-hindi-demo

- Run `kathbath-hindi-demo`, 2026-12-14T18:46:20+00:00, tuner 0.0.1 (commit 5c16b9e)
- Data: Kathbath Hindi (AI4Bharat), valid split, 300 clips: 300 utterances, 27.54 min of audio. References: Kathbath reference transcripts, not hand-corrected.
- Confidence intervals: paired bootstrap over utterances, 5000 resamples, seed 0, 95%.
- Machine: Windows-11-10.0.26300-SP0, 12 CPUs. Latency is wall-clock seconds per minute of audio, one file at a time.

## Ranking

Ranked by normalized WER. Lower is better.

| # | System | WER norm % (95% CI) | WER raw % | CER norm % | Entity acc. % | Latency s/audio-min p50 / p95 | Cost / 1000 min | Failures | Mostly Devanagari |
|---|---|---|---|---|---|---|---|---|---|
| 1 | whisper-small | 52.7 (50.5–54.9) | 54.3 (52.1–56.5) | 20.0 (18.9–21.3) | n/a (no entities) | 59.70 / 106.39 | n/a (self-hosted) | 0 | 298/300 |
| 2 | whisper-tiny | 99.0 (97.1–101.0) | 105.1 (103.6–106.7) | 92.3 (90.8–94.0) | n/a (no entities) | 27.03 / 76.57 | n/a (self-hosted) | 0 | 0/300 |
| 3 | whisper-base | 99.1 (97.2–101.1) | 104.6 (103.2–106.2) | 85.5 (83.6–87.3) | n/a (no entities) | 23.05 / 168.79 | n/a (self-hosted) | 0 | 23/300 |

Skipped systems:

- deepgram-nova-3 (deepgram): skipped: no API key (set DEEPGRAM_API_KEY)
- google-chirp-3 (google): skipped: no API key (set GOOGLE_ACCESS_TOKEN and GOOGLE_CLOUD_PROJECT)
- sarvam-saaras-v4 (sarvam): skipped: no API key (set SARVAM_API_KEY)

## Limits

- Read speech, not phone calls: clean studio-like audio, no telephony codecs.
- 20 speakers, Hindi only: no Hinglish code-switching, few digits or entities.
- References are Kathbath's own transcripts, not hand-corrected for this benchmark.
- Open models ran on a laptop CPU (int8); hosted latency would differ.

## Pairwise differences

A gap counts as clear only when its 95% interval excludes zero.

| Pair (normalized WER) | Difference, points (95% CI) | Verdict |
|---|---|---|
| whisper-tiny − whisper-base | -0.1 (-2.6 to 2.4) | no clear difference |
| whisper-tiny − whisper-small | 46.3 (43.6 to 49.0) | whisper-small better |
| whisper-base − whisper-small | 46.4 (43.7 to 49.1) | whisper-small better |

## Normalized WER % by tag

| Tag | Utterances | whisper-small | whisper-tiny | whisper-base |
|---|---|---|---|---|
| language_mix=hi | 300 | 52.7 | 99.0 | 99.1 |
| audio_quality=fair | 43 | 54.3 | 100.6 | 104.8 |
| audio_quality=good | 257 | 52.4 | 98.7 | 98.1 |
| labels=(none) | 300 | 52.7 | 99.0 | 99.1 |

## Versions

- whisper-small: faster-whisper 1.2.1 model=small compute=int8 beam=5 language=hi cpu_threads=6
- whisper-tiny: faster-whisper 1.2.1 model=tiny compute=int8 beam=5 language=hi cpu_threads=6
- whisper-base: faster-whisper 1.2.1 model=base compute=int8 beam=5 language=hi cpu_threads=6

## Worst 20: whisper-tiny

| Utterance | WER % | Reference | Output |
|---|---|---|---|
| 844424932405349-384-f_0001 | 210 | इसलिए युवाओं के लिए रोजगार के अवसरों की कमी है | So, this is why this is why we have to take care of the root of the root of the root. |
| 844424930655609-252-f_0001 | 187 | आधिकारिक रिपोर्ट में कहा गया कि कुछ हमलावरों को सऊदी अधिकारियों से रकम मिली थी | 阿di Karik report says that there is something else in our village and there is something else in our village and there is something else in our village. |
| 844424930800427-277-f_0001 | 182 | मुझे नहीं लगता कि मैं उसे लेकर कभी ठीक हो पाऊंगा | I am not sure whether I will take it or not, but I will take it as it is okay. |
| 844424930755436-277-f_0001 | 171 | स्थिति यह है कि सीमा की सुरक्षा को लेकर बीएसएफ भी बहुत चिंतित है | STITI yaa hei ki, Sima ki surakshak o lekar, B.S.A.V. B.O.O.O.O.O.O.O.O.O.O.OOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO |
| 844424930549648-229-f_0001 | 160 | प्रोपेगैंडा पोर्टल के प्रोपेगैंडा लेख में इस्तेमाल हुई खूबसूरत तस्वीर | Propeg and a portal ke Propeg and a lake male is the marui khubsur at the sphere. |
| 844424932803940-727-f_0001 | 156 | उन्हें लखनऊ स्थित पीजीआई में भर्ती कराया गया था | khune lakno estit pijiai me barti karaya gaya gaya gaya gaya gaya gaya gaya |
| 844424933487506-38-m_0001 | 154 | टीवी प्रस्तुतकर्ता टीएनटी एनटीवी और आरईएन टीवी पर कार्यक्रमों की लेखक भी हैं | TV Prostut Kartat, D-E-N-D, D-N-D-OR R-N-D-V-POR Karakramo ki lekak bhi hai |
| 844424932764620-727-f_0001 | 145 | अभ्यर्थियों को परीक्षा प्रश्नों के जवाब कंप्यूटर के जरिए देने होंगे | now we are at the top of Puriksha Prashnok which is going on in your computer. |
| 844424931200780-164-f_0001 | 136 | यह स्पष्ट नहीं है कि अन्नाद्रमुक कितने सीटों पर चुनाव लड़ेगी | Yes, it's past nahi hai ki, Anna Dramuk, kitt ne si tu pa chunao lorei ki. |
| 844424933485784-349-m_0001 | 133 | जमैका के गवर्नरजनरल यानि महाराज्यपाल जमैका की रानी के निवासिय स्थानीय राजप्रतिनिधि का पद है | Jamaika kai goa ner channeli ya ni maara japaa jamaika kira nika ni wa siya asthaneya jampird ni te ka poda hai |
| 844424930818107-939-f_0001 | 133 | नौकरी के लिए यह है उम्मीदवारों की आयु सीमा | Dr.D.K.L.A.E. is the son of Amidwarokhi Ayyosima. |
| 844424932860182-727-f_0001 | 131 | ऐसे में धार्मिक भावनाओं को ठेस पहुंचाने का मामला बनता ही नहीं है | Assi me dalnik baav nao ko tees pocha ne ka mamla bantai ne hai hai hai hai hai hai hai |
| 844424931075402-229-f_0001 | 130 | आने वाले समय में समाजवादी पार्टी और ताकतवर होकर उभरेगी | Arne vali Samayar Samayar Samayar Samayar Vadya Party and Takatvar Hukar Ubrei Ghi. |
| 844424933058722-888-f_0001 | 130 | जिस वजह से फिलाने की रेस ज्यादा इंट्रस्टिंग बन गई | This, for example, if you want to fly, it is an interesting one. |
| 844424933459525-759-m_0001 | 127 | महन्त संकट मोचन विश्वम्भर नाथ मिश्र से प्रसाद ग्रहण करते हैं | Mahant Shankar to mochan viswim par naath misre, say par sade grahan karte hai. |
| 844424931153774-164-f_0001 | 125 | बीएसई के मिडकैप और स्मॉलकैप सूचकांकों में भी गिरावट का रुख रहा | B.S.I.C.K.M. and Small Cams Search Kanko, may be Giravat Karokraha. |
| 844424933065568-888-f_0001 | 125 | जल्द ही इस मामले में कार्रवाई की जाएगी | Let's go to this marmalima kar vai ki jai ki |
| 844424933462229-38-m_0001 | 125 | युवाओं में यह बहुत पसंद किया जाता है | You are old, me, you are Mahood, person, kiya, jata hai. |
| 844424930986046-186-m_0001 | 123 | दोनों में सेल्फी फोकस्ड फीचर्स होंगे जो मीटू कैमरा टेक्नोलॉजी का इस्तेमाल करेंगे | 2. Now I will focus on selfie focus feature, which means camera technology will be used. |
| 844424933477544-662-m_0001 | 123 | इस ताल में नौकाविहार करने वालों को विशेष सुविधायें प्रदान की गयी है | 이 cetal me no ka vi har karni valu ko bisi asa subidha hai pradhan ki ka vi hai. |

## Worst 20: whisper-base

| Utterance | WER % | Reference | Output |
|---|---|---|---|
| 844424933260391-550-m_0001 | 200 | इससे सौरॉन को तुरन्त अंगूठी का पता लग जाता है | Զրոն Զրոն Զրոն ֲ Simply click on the button, you will see a lot of difference between these two types. |
| 844424932930357-888-f_0001 | 191 | एनआईए की जांच में इस बात का खुलासा हो चुका है | In A.E. Gejansh, M.I.P. In A.E Gejansh, M.I.P. In A.E. Gejansh, M.I.P. |
| 844424933492399-38-m_0001 | 156 | द एग्जैमिनर में छपा इसका इकलौता रिव्यू नकारात्मक था | 10 ایک جمینر میں چپا ایش کا ایک لطا ریگیون اور نکر انتا تھا |
| 844424930938569-326-f_0001 | 155 | उन्होंने कहा कि हिमाचल के साथ मेरा पुराना नाता रहा है | He has said that he is not old with the image of the image of the image. |
| 844424933063812-888-f_0001 | 144 | यह फोन स्नैपडील पर एक्सक्लूसिव रूप से उपलब्ध है | This phone is a snap-deal press close to the front of the phone. |
| 844424931220744-164-f_0001 | 143 | कुछ लोगों ने लाल किले पर चढकर ध्वज स्तंभ पर धार्मिक झंडा लगा दिया | Kus logo ne lal kile pa chadkat dha dha dha dha dha dha dha dha dha dha dha dha dha |
| 844424933478724-349-m_0001 | 142 | उनके पिता दीवान बासुदेव कानूनगो थे और उनकी माँ पद्मावती देवी थीं | اُن کے پیدا دیوان و سودے کنگو تھے اور اُن کی ماء پد ماء کے دیبی تھے |
| 844424931075402-229-f_0001 | 140 | आने वाले समय में समाजवादी पार्टी और ताकतवर होकर उभरेगी | آنے والے سمے میں سماج وڑی پاٹی اور تاکت ور ہو کر روبرے گی |
| 844424933475878-38-m_0001 | 138 | भारतीय भाषाओं में टाइप फेस डिजाइन की स्थिति | bhaj bhaj tiya bha sao me type face design key city |
| 844424932368408-1160-m_0001 | 136 | इसकी मुख्य वजह समूह की प्रमुख कंपनियों की कमजोर लाभप्रदता है | اس کی مکی وجہ سمو کی پرمک کمپنیوں کی کم جو لگ پر دیتا ہے |
| 844424930655609-252-f_0001 | 133 | आधिकारिक रिपोर्ट में कहा गया कि कुछ हमलावरों को सऊदी अधिकारियों से रकम मिली थी | ھا دی کاری کری پورٹ میں کہا دیا کہ کچھ ہملا وڑھا کو ساغ دیاد کاریوں سے رکم ملی تھی |
| 844424931066574-326-f_0001 | 133 | बैठक में जिलावार कार्यकर्ताओं ने लोकसभा चुनाव में पराजय के कारणों का भी जिक्र किया | بیٹھیک میں جیلہ وار کاری کرتا ہوں نے لکھ سبہ چناؤв میں پر آجے کے کارنوں کا بھی ذکر کیا |
| 844424932594332-645-f_0001 | 133 | जिसके चलते उनकी गिनती बोल्ड और क्लासी एक्ट्रेस में की जाती है | جس کے چلتے ہیں ان کے گنتی بول اور کلاسی ایک پرس میں کی جاتی ہے |
| 844424933477086-662-m_0001 | 133 | डिस्क एन्क्रिप्शन सभी स्थितियों में फ़ाइल एन्क्रिप्शन की जगह नहीं लेता है | This n-tripson, Sabi, In this video, File n-tripson is not available in this video. |
| 844424932569240-645-f_0001 | 127 | इस महीने में दूसरे का दिया हुआ भात नहीं खाना चाहिए | اس mahi ne mey t usre kadya wa baat na hi khana chai ye |
| 844424930940656-326-f_0001 | 127 | घर में आग लगने की आशंका वश वह शोर मचाकर लोगों को इकट्ठा कर लिया | گھر میں آگ لگنے کی آشن کا وش ہوہ ہے شور مچھا کر لوگوں کو ایک کرتا کر لیا |
| 844424931054620-384-f_0001 | 125 | इसलिए जनमानस और सरकार में कई बार आपसी टकराव दिखने को मिलेगा | اس لیے جن مانس اور سرکار میں کئی بار آفسی تکراہ دکھنے کو ملے کا. |
| 844424933480801-38-m_0001 | 125 | यह पहले मुरादाबाद ज़िले का एक हिस्सा था | یا پہلے مرادہ دا بات جلے کا ایک اچھا تھا |
| 844424930758905-277-f_0001 | 123 | शाओमी कंपनी अपने ग्रहको के लिए बेहतरीन से बेहतरीन फोन लाते रहती है | Shao Mi Company, اپنے گراھا کو کلی ہے, بہتر ان سے بہتر انфون لاتے ریتی ہے. |
| 844424933480347-662-m_0001 | 123 | परंतु उसके बाद उत्तर भारतीय रंगमंच पर अनेक नए दृश्य उपस्थित हुए थे | پرانتو اس کے بعد اتر بھارتیہ رنگ مانچ پر آنے کنائی دریسے وہ پستید ہوئے تھے |

## Worst 20: whisper-small

| Utterance | WER % | Reference | Output |
|---|---|---|---|
| 844424933063812-888-f_0001 | 189 | यह फोन स्नैपडील पर एक्सक्लूसिव रूप से उपलब्ध है | ये फों स्नब दील पर इस्कलुज़े फ्रुट्म्सर खलब �their phone snap deal is exclusive loop of the club. |
| 844424933477613-349-m_0001 | 125 | बाभनलाय बीहता पटना बिहार स्थित एक गाँव है | पाब हन लाई भी हता पतना भी हार इस्तिते गाँ है |
| 844424933485789-349-m_0001 | 100 | खुशवन्त सिंह के उपन्यासों में प्रसिद्ध हैं डेल्ही ट्रेन टू पाकिस्तान दि कंपनी ऑफ़ वूमन | वूस्वान्त सींग की उपनी आशो में प्रशीद है देलिही त्रेएं त्रू पकिस्टान दी कमपनी अब हूमान |
| 844424933492395-38-m_0001 | 100 | गाइड अंग्रेजी भाषा के महान भारतीय उपन्यासकार आर के नारायण का उपन्यास है | गई दंगरे गी बासा के महन पारे तिया उपन्यान सकर आर्के नारायं का उपन्यान से |
| 844424930501884-229-f_0001 | 100 | शिवाजी महाराज के वंशज उदयनराजे भोसले भाजपा में हुए शामिल | शिबाजी माराज के वन्षर उदियन राजे भो सले बाच्पा में शामिल हुए |
| 844424932764620-727-f_0001 | 91 | अभ्यर्थियों को परीक्षा प्रश्नों के जवाब कंप्यूटर के जरिए देने होंगे | आब ही आदतियों को प्रिक्षा प्रश्नो के ज़ो आप कुप्ष्रा के जर्टेने होंगे |
| 844424933487453-38-m_0001 | 91 | धीरेधीरे दोनो देशों के बीच राजनैतिक और सांस्कृतिक सम्बंध स्थापित हुए | तिरे तिरे तुनो देसोके भीच राजनितिक और सास क्रूटिक सबंध स्तापित हुए |
| 844424933255417-550-m_0001 | 89 | रक्तचाप की दवा रक्त वाहिकाओं को आराम पहुंचाती है | रक्त साप की दवारक्त वाही काँ को औराम पहुचाती हैं |
| 844424933480883-38-m_0001 | 89 | सेराखार अमृतपुर फर्रुखाबाद उत्तर प्रदेश स्थित एक गाँव है | शेराखार आम्रुत्पोर फरुदाबाद उत्टर पदेस्ती ते गाव है |
| 844424933492399-38-m_0001 | 89 | द एग्जैमिनर में छपा इसका इकलौता रिव्यू नकारात्मक था | तब अग्जमिनर में चप्पा इसका एक लोटा रिविन करन तब था |
| 844424933485784-349-m_0001 | 87 | जमैका के गवर्नरजनरल यानि महाराज्यपाल जमैका की रानी के निवासिय स्थानीय राजप्रतिनिधि का पद है | जमाएका के गोवरनुर जन्वोलियानी महार जबाल जमाएका की डानिके निवास यो अस्तानिया जन्प्रद निदिका पुद है |
| 844424933258319-550-m_0001 | 85 | इसमें पीले रंग के लिए चुटकी भर हल्दी भी डाली जा सकती है | इस में पिले रंक के लिए शुट्की पर अल्दी भी डली जैसकती हैं |
| 844424933487458-38-m_0001 | 85 | धीरेधीरे ऐसे कई निर्माणकार्य उत्तर की ओर विस्तार करते हुए राजस्थान में बढ़े | तीरे तीरे से कई निर्मन कारियो उतर की और विस्टार करते हुए राजेस तन में बड़े |
| 844424933487506-38-m_0001 | 85 | टीवी प्रस्तुतकर्ता टीएनटी एनटीवी और आरईएन टीवी पर कार्यक्रमों की लेखक भी हैं | तीवी प्रस्तूथ कता दीन्टी और अरिन तीवी प्र कार्ये क्रमोग की लेखग भी है |
| 844424930867527-326-f_0001 | 83 | नीतीश कुमार को तेजस्वी यादव ने ट्वीट करके नागपंचमी की शुभकामनाएं दी | नितीश कुमार को तैजस्वी यादाव ने Tweet कर के नाग पंष्मी की शुबकाम नाइदीं |
| 844424931153774-164-f_0001 | 83 | बीएसई के मिडकैप और स्मॉलकैप सूचकांकों में भी गिरावट का रुख रहा | बी आशी के मिट कैंप और इस मुल कैंप सुचकांखो में भी गिरावत का रोख रहा |
| 844424932930357-888-f_0001 | 82 | एनआईए की जांच में इस बात का खुलासा हो चुका है | इस बता खलासा होचुका है |
| 844424933462464-662-m_0001 | 82 | इसका पुराना नाम टेल्को टाटा इंजिनीयरिंग ऐंड लोकोमोटिव कंपनी लिमिटेड था | इसका पुराना नाम, तेलको ताता, एंजिनेरिंग अंद लोको मोटिव कमपनी लिमिटेद ठा |
| 844424933532682-759-m_0001 | 82 | लोहरदगा मीटर गेज रेलवे लाईन द्वारा रांची से जुड़ा हुआ है | लोहर दगा मिटर गेज लेल्वे लाई दूरा राज्ची से जुरा हूँआ है |
| 844424933461637-349-m_0001 | 80 | लेकिन बीच की किसी कमजोर कड़ी के कारण यह सूचना ब्रिटिश हकुमत तक पहुंच गयी | लेकिन बीज की की सी कमच्वर करडी के कारडी या सुचना बीलिटी सुखुमत तक पूँज गये। |
