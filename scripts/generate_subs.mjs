import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

/**
 * Generates clean, zero-spoiler-until-reveal multi-language YouTube CC subtitle (.srt) files
 * for any PixelCut episode from config.json + build/plan.json.
 * Usage: node scripts/generate_subs.mjs --episode episodes/01-example [--langs en,ko,ja,es,de,fr,pt,id,ru,vi,th,ar]
 */
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WORKSPACE = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const epIdx = args.indexOf('--episode');
const EP_DIR = epIdx >= 0 ? path.resolve(WORKSPACE, args[epIdx + 1]) : path.join(WORKSPACE, 'episodes', '01-example');
const langsIdx = args.indexOf('--langs');

const config = JSON.parse(fs.readFileSync(path.join(EP_DIR, 'config.json'), 'utf8'));
const planPath = path.join(EP_DIR, 'build', 'plan.json');
const plan = fs.existsSync(planPath)
  ? JSON.parse(fs.readFileSync(planPath, 'utf8'))
  : { revealTime: 23.85, totalDuration: 27.65 };

const DIFF = config.difficulty ?? 6;
const HAS_EGG = Boolean(config.easterEgg);
const REV = Number(plan.revealTime || 23.85);
const END = Number(plan.totalDuration || 27.65);

const ansEn = config.answerEn || 'ANSWER';
const ansKo = config.answerKo || ansEn;
const ansJa = config.answerJa || ansEn;

function fmtSrt(sec) {
  const s = Math.max(0, sec);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const whole = Math.floor(s % 60);
  const ms = Math.round((s - Math.floor(s)) * 1000);
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(whole).padStart(2, '0')},${String(ms).padStart(3, '0')}`;
}

const TEMPLATES = {
  en: {
    open: `Can you guess who this is before cut 222? (Difficulty ${DIFF}/10)`,
    mid: HAS_EGG ? 'Keep watching closely... something is hiding in the background!' : 'Getting closer! Drop the exact cut number when you spot it!',
    rev: `Answer: ${ansEn}! Which cut did you guess it at?`,
    egg: 'Did you spot the hidden object? Rewatch to catch it!',
  },
  ko: {
    open: `222컷 전에 누구인지 맞힐 수 있나요? (난이도 ${DIFF}/10)`,
    mid: HAS_EGG ? '집중해서 보세요... 배경 어딘가에 비밀 물체가 숨어 있어요!' : '점점 선명해집니다! 눈치챈 컷 수를 댓글로 남겨주세요!',
    rev: `정답: ${ansKo}! 몇 컷에서 맞히셨나요?`,
    egg: '배경에 숨은 물체 찾으셨나요? 놓쳤다면 다시 돌려보세요!',
  },
  ja: {
    open: `222カット前に誰か分かりますか？（難易度 ${DIFF}/10）`,
    mid: HAS_EGG ? 'よく見て…背景にこっそり秘密のアイテムが隠れています！' : 'だんだん見えてきました！分かったカット数をコメントしてね！',
    rev: `正解：${ansJa}！何カット目で分かりましたか？`,
    egg: '背景の隠しアイテム、見つけられましたか？',
  },
  es: {
    open: `¿Puedes adivinar quién es antes del corte 222? (Dificultad ${DIFF}/10)`,
    mid: HAS_EGG ? 'Mira bien el fondo... ¡algo secreto está escondido!' : '¡Cada vez más cerca! Comenta en qué corte lo adivinaste.',
    rev: `Respuesta: ${ansEn}. ¿En qué corte lo descubriste?`,
    egg: '¿Viste el objeto secreto en el fondo? ¡Vuelve a verlo!',
  },
  pt: {
    open: `Consegue adivinhar quem é antes do corte 222? (Dificuldade ${DIFF}/10)`,
    mid: HAS_EGG ? 'Olhe bem para o fundo... há algo secreto escondido!' : 'Está ficando claro! Comente em qual corte você acertou!',
    rev: `Resposta: ${ansEn}! Em qual corte você descobriu?`,
    egg: 'Você viu o objeto secreto no fundo? Assista de novo!',
  },
  id: {
    open: `Bisa tebak siapa ini sebelum 222 potongan? (Level ${DIFF}/10)`,
    mid: HAS_EGG ? 'Perhatikan latar belakangnya... ada benda rahasia yang muncul!' : 'Makin jelas! Tulis di komentar kamu ketebak di potongan ke berapa!',
    rev: `Jawaban: ${ansEn}! Kamu ketebak di potongan ke berapa?`,
    egg: 'Kamu sadar ada benda tersembunyi di belakang? Coba tonton ulang!',
  },
  de: {
    open: `Errätst du vor Schnitt 222, wer das ist? (Schwierigkeit ${DIFF}/10)`,
    mid: HAS_EGG ? 'Schau genau hin... im Hintergrund versteckt sich etwas!' : 'Es wird schärfer! Schreib deine genaue Schnittzahl in die Kommentare!',
    rev: `Antwort: ${ansEn}! Bei welchem Schnitt hast du es erkannt?`,
    egg: 'Hast du das geheime Objekt im Hintergrund entdeckt?',
  },
  fr: {
    open: `Peux-tu deviner qui c'est avant la coupe 222 ? (Difficulté ${DIFF}/10)`,
    mid: HAS_EGG ? 'Regarde bien le fond... un objet secret est caché !' : 'Ça devient net ! Commente le numéro exact de coupe !',
    rev: `Réponse : ${ansEn} ! À quelle coupe as-tu trouvé ?`,
    egg: "As-tu repéré l'objet secret en arrière-plan ?",
  },
  ru: {
    open: `Угадаешь, кто это, до 222-го разреза? (Сложность ${DIFF}/10)`,
    mid: HAS_EGG ? 'Смотри внимательно на фон... там спрятан секретный предмет!' : 'Уже почти ясно! Напиши в комментариях номер разреза!',
    rev: `Ответ: ${ansEn}! На каком разрезе ты угадал?`,
    egg: 'Заметил скрытый предмет на фоне? Пересмотри ещё раз!',
  },
  vi: {
    open: `Bạn có đoán được ai trước nhát cắt 222 không? (Độ khó ${DIFF}/10)`,
    mid: HAS_EGG ? 'Nhìn kỹ nền phía sau nhé... có vật bí mật xuất hiện đấy!' : 'Rõ dần rồi! Bình luận số nhát cắt bạn đoán trúng nhé!',
    rev: `Đáp án: ${ansEn}! Bạn đoán ra ở nhát cắt thứ mấy?`,
    egg: 'Bạn có thấy vật bí mật phía sau không? Xem lại ngay nhé!',
  },
  th: {
    open: `ทายออกไหมว่าคือใครก่อนตัดครบ 222 ครั้ง? (ระดับ ${DIFF}/10)`,
    mid: HAS_EGG ? 'สังเกตฉากหลังให้ดี... มีของลับซ่อนอยู่ด้วยนะ!' : 'เริ่มชัดแล้ว! คอมเมนต์บอกหน่อยว่าทายออกตอนตัดครั้งที่เท่าไหร่!',
    rev: `เฉลย: ${ansEn}! คุณทายออกตอนตัดครั้งที่เท่าไหร่?`,
    egg: 'เห็นของลับที่ซ่อนอยู่ด้านหลังไหม? ลองดูอีกรอบสิ!',
  },
  ar: {
    open: `هل يمكنك تخمين من هذا قبل القطع 222؟ (الصعوبة ${DIFF}/10)`,
    mid: HAS_EGG ? 'راقب الخلفية جيداً... هناك شيء سري يظهر!' : 'أصبحت الصورة أوضح! اكتب رقم القطع في التعليقات!',
    rev: `الإجابة: ${ansEn}! عند أي قطع عرفت الشخصية؟`,
    egg: 'هل لاحظت الشيء السري في الخلفية؟ أعد المشاهدة!',
  },
};

const reqLangs = langsIdx >= 0
  ? args[langsIdx + 1].split(',').map((s) => s.trim()).filter((l) => TEMPLATES[l])
  : Object.keys(TEMPLATES);

const outDir = path.join(EP_DIR, 'subs');
fs.mkdirSync(outDir, { recursive: true });

for (const lang of reqLangs) {
  const t = TEMPLATES[lang];
  const eggCueSplit = HAS_EGG ? Math.min(END - 1.05, REV + 0.85) : END - 0.1;
  const cues = [
    [0.2, 4.2, t.open],
    [Math.max(5.0, REV * 0.42), Math.max(8.5, REV * 0.62), t.mid],
    [REV, eggCueSplit, t.rev],
  ];
  if (HAS_EGG) {
    cues.push([eggCueSplit + 0.02, END - 0.05, t.egg]);
  }
  const body = cues.map(([a, b, txt], i) => `${i + 1}\n${fmtSrt(a)} --> ${fmtSrt(b)}\n${txt}\n`).join('\n');
  fs.writeFileSync(path.join(outDir, `${lang}.srt`), body, 'utf8');
}
console.log(`[generate_subs] Generated ${reqLangs.length} .srt tracks (${reqLangs.join(',')}) -> ${outDir}`);
