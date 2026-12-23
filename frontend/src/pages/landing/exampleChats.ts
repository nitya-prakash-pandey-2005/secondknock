export type ChatLanguage = "en" | "hi" | "hinglish" | "ta";

interface Line {
  from: "bot" | "customer";
  text: string;
}

/** `tag` is the standard language tag, which picks the font and the reading voice. */
export const CHAT_LANGUAGES: readonly { id: ChatLanguage; name: string; tag: string }[] = [
  { id: "en", name: "English", tag: "en" },
  { id: "hi", name: "हिन्दी", tag: "hi" },
  { id: "hinglish", name: "Hinglish", tag: "hi-Latn" },
  { id: "ta", name: "தமிழ்", tag: "ta" },
];

const bot = (text: string): Line => ({ from: "bot", text });
const customer = (text: string): Line => ({ from: "customer", text });

// One invented case, told four times. The day is Friday 8 January 2027.
const CHATS: Record<ChatLanguage, Line[]> = {
  en: [
    bot(
      "Hello. I am the automated assistant for your online order. The courier could not reach you today. Which day and time suit you: morning, afternoon or evening? Reply STOP to end these messages.",
    ),
    customer("Tomorrow evening"),
    bot("Saturday, 9 January, evening. Shall I book this?"),
    customer("Yes but make it afternoon"),
    bot("Changed to Saturday, 9 January, afternoon. Shall I book this?"),
    customer("Yes"),
    bot("Booked. The courier system has confirmed Saturday, 9 January, afternoon."),
  ],
  hi: [
    bot(
      "नमस्ते। मैं आपके ऑनलाइन ऑर्डर का ऑटोमेटेड असिस्टेंट हूँ। आज कूरियर आपसे मिल नहीं पाया। दोबारा डिलीवरी किस दिन और किस समय चाहिए: सुबह, दोपहर या शाम? मैसेज बंद करने के लिए STOP लिखें।",
    ),
    customer("कल शाम"),
    bot("शनिवार, 9 जनवरी, शाम। क्या यह बुक कर दूँ?"),
    customer("हाँ, लेकिन दोपहर में"),
    bot("ठीक है, अब शनिवार, 9 जनवरी, दोपहर। क्या यह बुक कर दूँ?"),
    customer("हाँ"),
    bot("बुक हो गया। कूरियर सिस्टम ने शनिवार, 9 जनवरी, दोपहर की पुष्टि कर दी है।"),
  ],
  hinglish: [
    bot(
      "Namaste. Main aapke online order ka automated assistant hoon. Aaj courier aapse mil nahi paya. Dobara delivery kis din aur kis time chahiye: subah, dopahar ya shaam? Messages band karne ke liye STOP likhein.",
    ),
    customer("kal shaam"),
    bot("Saturday, 9 January, shaam. Book kar doon?"),
    customer("haan but dopahar mein"),
    bot("Theek hai, ab Saturday, 9 January, dopahar. Book kar doon?"),
    customer("haan"),
    bot("Book ho gaya. Courier system ne Saturday, 9 January, dopahar confirm kar diya hai."),
  ],
  ta: [
    bot(
      "வணக்கம். நான் உங்கள் ஆன்லைன் ஆர்டருக்கான தானியங்கி உதவியாளர். இன்று கூரியரால் உங்களைச் சந்திக்க முடியவில்லை. மீண்டும் டெலிவரி எந்த நாள், எந்த நேரம் வேண்டும்: காலை, மதியம் அல்லது மாலை? செய்திகளை நிறுத்த STOP என்று அனுப்புங்கள்.",
    ),
    customer("நாளை மாலை"),
    bot("சனிக்கிழமை, ஜனவரி 9, மாலை. இதைப் பதிவு செய்யட்டுமா?"),
    customer("ஆம், ஆனால் மதியம்"),
    bot("சரி, இப்போது சனிக்கிழமை, ஜனவரி 9, மதியம். இதைப் பதிவு செய்யட்டுமா?"),
    customer("ஆம்"),
    bot("பதிவு ஆகிவிட்டது. சனிக்கிழமை, ஜனவரி 9, மதியம் என்று கூரியர் அமைப்பு உறுதி செய்துள்ளது."),
  ],
};

export const exampleChat = (language: ChatLanguage): readonly Line[] => CHATS[language];
