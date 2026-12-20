import React from 'react';
import { Link } from 'react-router-dom';
import {
  Snowflake,
  Mic,
  CloudSnow,
  HeartHandshake,
  ShieldAlert,
  ArrowRight,
  Languages,
  CheckCircle2,
  BellRing,
  Smartphone,
  LayoutDashboard,
  LogOut,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { useLocale } from '../contexts/LocaleContext';

export const HomePage: React.FC = () => {
  const { isAuthenticated, user, logout } = useAuth();
  const { language, setLanguage, t } = useLocale();

  const isHindi = language === 'hi-IN';

  return (
    <div className="min-h-screen bg-winter-cream text-winter-navy">
      {/* Top Navigation */}
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-winter-navy text-teal-200 shadow-sm">
              <Snowflake className="h-5 w-5" />
            </span>
            <div>
              <span className="block text-base font-bold leading-tight text-winter-navy">
                {t.appName}
              </span>
              <span className="block text-xs text-winter-slate">
                {isHindi ? 'परिवार देखभाल वेब पोर्टल' : 'Family Wellbeing Portal'}
              </span>
            </div>
          </Link>

          <div className="flex items-center gap-2 sm:gap-3">
            <button
              type="button"
              onClick={() => setLanguage(isHindi ? 'en-IN' : 'hi-IN')}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-winter-slate transition hover:bg-slate-50"
              aria-label="Toggle UI language"
            >
              <Languages className="h-3.5 w-3.5" />
              {isHindi ? 'English' : 'हिन्दी'}
            </button>

            {isAuthenticated ? (
              <>
                <Link
                  to="/family"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-winter-navy px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-winter-slate sm:text-sm"
                >
                  <LayoutDashboard className="h-4 w-4" />
                  {t.nav.familyHome}
                </Link>
                <button
                  type="button"
                  onClick={logout}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-winter-navy transition hover:bg-slate-100 sm:text-sm"
                >
                  <LogOut className="h-4 w-4" />
                  <span className="hidden sm:inline">{t.nav.logout}</span>
                </button>
              </>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-winter-navy transition hover:bg-slate-50 sm:text-sm"
                >
                  {t.nav.login}
                </Link>
                <Link
                  to="/signup"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-winter-teal px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-winter-navy sm:text-sm"
                >
                  {t.nav.signup}
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-slate-200/70 bg-gradient-to-b from-white via-winter-cream to-winter-cream">
        <div className="mx-auto grid max-w-7xl items-center gap-10 px-4 py-14 sm:px-6 lg:grid-cols-12 lg:py-20">
          <div className="lg:col-span-7">
            <div className="inline-flex items-center gap-2 rounded-full border border-teal-200 bg-teal-50/80 px-3.5 py-1.5 text-xs font-semibold text-winter-teal">
              <CloudSnow className="h-3.5 w-3.5" />
              {isHindi
                ? 'सर्दी-सजग देखभाल · हिन्दी और अंग्रेज़ी'
                : 'Winter-Aware Elder Care · Hindi & English'}
            </div>

            <h1 className="mt-5 text-3xl font-extrabold tracking-tight text-winter-navy sm:text-5xl sm:leading-[1.12]">
              {isHindi
                ? 'अकेले रहने वाले बुजुर्गों के लिए दैनिक आवाज़ साथी, परिवार के लिए स्पष्ट भरोसा।'
                : 'Warm daily voice check-ins for elders living alone—and calm clarity for families.'}
            </h1>

            <p className="mt-5 max-w-2xl text-base leading-relaxed text-winter-slate sm:text-lg">
              {isHindi
                ? 'विंटर साथी हर दिन आपके बुजुर्गों से सरल बातचीत में हालचाल पूछता है, मौसम और दवा की याद रखता है, और किसी भी जोखिम पर परिवार को तुरंत स्पष्ट कारण के साथ अलर्ट भेजता है।'
                : 'Winter Saathi checks in gently by voice in Hindi or English, tracks local winter cold-wave context and daily routines, and gives families explainable wellbeing alerts without replacing medical care.'}
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3.5">
              {isAuthenticated ? (
                <Link
                  to="/family"
                  className="inline-flex items-center gap-2 rounded-2xl bg-winter-navy px-6 py-3.5 text-sm font-semibold text-white shadow-lg shadow-slate-300/60 transition hover:bg-winter-slate"
                >
                  {isHindi ? 'परिवार पोर्टल खोलें' : 'Go to Family Portal'}
                  <ArrowRight className="h-4 w-4" />
                </Link>
              ) : (
                <>
                  <Link
                    to="/signup"
                    className="inline-flex items-center gap-2 rounded-2xl bg-winter-navy px-6 py-3.5 text-sm font-semibold text-white shadow-lg shadow-slate-300/60 transition hover:bg-winter-slate"
                  >
                    {isHindi ? 'परिवार खाता बनाएं' : 'Create Family Account'}
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                  <Link
                    to="/login"
                    className="inline-flex items-center gap-2 rounded-2xl border border-slate-300 bg-white px-6 py-3.5 text-sm font-semibold text-winter-navy transition hover:border-winter-teal hover:bg-winter-mist/40"
                  >
                    {t.nav.login}
                  </Link>
                </>
              )}
            </div>

            {isAuthenticated && user && (
              <p className="mt-3 text-xs font-medium text-winter-teal">
                {isHindi ? `लॉग इन: ${user.email}` : `Signed in as ${user.email}`}
              </p>
            )}
          </div>

          {/* Right-side workflow preview card */}
          <div className="lg:col-span-5">
            <div className="rounded-3xl border border-slate-200/90 bg-white p-6 shadow-xl shadow-slate-200/60 sm:p-7">
              <div className="flex items-center justify-between border-b border-slate-100 pb-4">
                <div className="flex items-center gap-2.5">
                  <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-winter-mist text-winter-teal">
                    <HeartHandshake className="h-5 w-5" />
                  </span>
                  <div>
                    <p className="text-sm font-bold text-winter-navy">
                      {isHindi ? 'दैनिक देखभाल चक्र' : 'How Each Daily Check-In Works'}
                    </p>
                    <p className="text-xs text-winter-slate">
                      {isHindi ? 'कोई जटिल ऐप सेटअप नहीं' : 'Simple, private, and explainable'}
                    </p>
                  </div>
                </div>
              </div>

              <ol className="mt-5 space-y-4">
                <li className="flex items-start gap-3.5 rounded-2xl bg-winter-cream/80 p-3.5">
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-winter-navy text-xs font-bold text-white">
                    1
                  </span>
                  <div>
                    <p className="text-sm font-semibold text-winter-navy">
                      {isHindi ? 'परिवार प्रोफ़ाइल सेट करता है' : 'Family sets up the care profile'}
                    </p>
                    <p className="mt-0.5 text-xs leading-relaxed text-winter-slate">
                      {isHindi
                        ? 'दवाइयां, चेक-इन समय, आपातकालीन संपर्क और सहमति जोड़ें।'
                        : 'Add medicines, check-in schedule, emergency contacts, and consent from this web portal.'}
                    </p>
                  </div>
                </li>

                <li className="flex items-start gap-3.5 rounded-2xl bg-winter-cream/80 p-3.5">
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-winter-teal text-xs font-bold text-white">
                    2
                  </span>
                  <div>
                    <p className="text-sm font-semibold text-winter-navy">
                      {isHindi ? 'बुजुर्ग एक टैप में बात करते हैं' : 'Elder speaks via one-tap link'}
                    </p>
                    <p className="mt-0.5 text-xs leading-relaxed text-winter-slate">
                      {isHindi
                        ? 'बुजुर्गों के लिए पासवर्ड की जरूरत नहीं — केवल लिंक खोलें और बोलें।'
                        : 'No passwords for elders. They open their dedicated link and speak naturally or type.'}
                    </p>
                  </div>
                </li>

                <li className="flex items-start gap-3.5 rounded-2xl bg-winter-cream/80 p-3.5">
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-winter-sky text-xs font-bold text-white">
                    3
                  </span>
                  <div>
                    <p className="text-sm font-semibold text-winter-navy">
                      {isHindi
                        ? 'स्पष्ट कारण सहित परिवार को अलर्ट'
                        : 'Explainable alerts & trend clarity'}
                    </p>
                    <p className="mt-0.5 text-xs leading-relaxed text-winter-slate">
                      {isHindi
                        ? 'सर्दी, चूक गई दवा या लक्षणों पर तुरंत "यह अलर्ट क्यों आया?" विवरण देखें।'
                        : 'See 7-day wellbeing trends, missed-window escalations, and exact reasons behind every alert.'}
                    </p>
                  </div>
                </li>
              </ol>
            </div>
          </div>
        </div>
      </section>

      {/* Capabilities Grid */}
      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6">
        <div className="max-w-2xl">
          <h2 className="text-2xl font-bold text-winter-navy sm:text-3xl">
            {isHindi
              ? 'बुजुर्गों की गरिमा और परिवार की शांति के लिए निर्मित'
              : 'Built for elder comfort and family peace of mind'}
          </h2>
          <p className="mt-2 text-sm text-winter-slate sm:text-base">
            {isHindi
              ? 'वेब पोर्टल पर पूरा नियंत्रण और बुजुर्गों के लिए सरल आवाज़ अनुभव।'
              : 'A full web portal for families paired with a distraction-free voice check-in experience for elders.'}
          </p>
        </div>

        <div className="mt-8 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-teal-50 text-winter-teal">
              <Mic className="h-5 w-5" />
            </div>
            <h3 className="mt-4 text-base font-bold text-winter-navy">
              {isHindi ? 'आवाज़-प्रथम चेक-इन' : 'Voice-First Check-Ins'}
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-winter-slate">
              {isHindi
                ? 'हिन्दी और अंग्रेज़ी में सहज बातचीत, साथ ही ज़रूरत पड़ने पर लिखकर जवाब देने का विकल्प।'
                : 'Natural Hindi and English voice conversations with a built-in type-instead fallback.'}
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-sky-50 text-winter-sky">
              <CloudSnow className="h-5 w-5" />
            </div>
            <h3 className="mt-4 text-base font-bold text-winter-navy">
              {isHindi ? 'सर्दी और मौसम संदर्भ' : 'Winter Weather Context'}
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-winter-slate">
              {isHindi
                ? 'शहर के तापमान, शीतलहर और कमरे की गर्माहट के अनुसार जोखिम का आकलन।'
                : 'Evaluates cold-wave temperatures and indoor heating alongside reported symptoms.'}
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-amber-50 text-winter-amber">
              <BellRing className="h-5 w-5" />
            </div>
            <h3 className="mt-4 text-base font-bold text-winter-navy">
              {isHindi ? 'स्पष्ट अलर्ट कारण' : 'Explainable Alerts'}
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-winter-slate">
              {isHindi
                ? 'हर अलर्ट के साथ "यह अलर्ट क्यों आया?" पैनल और तुरंत 112 आपातकालीन सहायता।'
                : 'Every alert includes transparent evidence rules and immediate 112 guidance for critical flags.'}
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-50 text-winter-sage">
              <CheckCircle2 className="h-5 w-5" />
            </div>
            <h3 className="mt-4 text-base font-bold text-winter-navy">
              {isHindi ? 'सहमति और गोपनीयता' : 'Consent & Isolation'}
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-winter-slate">
              {isHindi
                ? 'स्पष्ट सहमति रिकॉर्ड और अलग बुजुर्ग टोकन लिंक जिन्हें कभी भी रद्द किया जा सकता है।'
                : 'Explicit consent tracking and revocable elder links kept strictly separate from family accounts.'}
            </p>
          </div>
        </div>
      </section>

      {/* Web Portal vs Elder PWA section */}
      <section className="mx-auto max-w-7xl px-4 pb-16 sm:px-6">
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-3xl border border-slate-200/90 bg-white p-7 shadow-sm">
            <div className="flex items-center gap-3">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-winter-navy text-teal-200">
                <LayoutDashboard className="h-5 w-5" />
              </span>
              <div>
                <h3 className="text-lg font-bold text-winter-navy">
                  {isHindi ? 'परिवार के लिए (वेब पोर्टल)' : 'For Families (Web Portal)'}
                </h3>
                <p className="text-xs text-winter-slate">
                  {isHindi ? 'डेस्कटॉप या मोबाइल ब्राउज़र से प्रबंधित करें' : 'Manage from any browser'}
                </p>
              </div>
            </div>
            <ul className="mt-5 space-y-2.5 text-sm text-winter-slate">
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-winter-teal" />
                {isHindi
                  ? 'बुजुर्ग प्रोफ़ाइल, दवाइयां और चेक-इन समय जोड़ें'
                  : 'Create elder profiles, medicines, and check-in windows'}
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-winter-teal" />
                {isHindi
                  ? 'त्योहार यात्रा मोड से अतिरिक्त चेक-इन शेड्यूल करें'
                  : 'Enable Festive Travel Mode for extra check-ins while away'}
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-winter-teal" />
                {isHindi
                  ? 'रुझान, यादें और अलर्ट स्वीकार करें'
                  : 'Track 7-day trends, continuity memories, and acknowledge alerts'}
              </li>
            </ul>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link
                to={isAuthenticated ? '/family' : '/signup'}
                className="inline-flex items-center gap-1.5 rounded-xl bg-winter-navy px-4 py-2.5 text-xs font-semibold text-white hover:bg-winter-slate"
              >
                {isAuthenticated
                  ? t.nav.familyHome
                  : isHindi
                    ? 'अभी खाता बनाएं'
                    : 'Get Started Free'}
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
              {!isAuthenticated && (
                <Link
                  to="/login"
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-4 py-2.5 text-xs font-semibold text-winter-navy hover:bg-slate-50"
                >
                  {t.nav.login}
                </Link>
              )}
            </div>
          </div>

          <div className="rounded-3xl border border-slate-200/90 bg-winter-mist/60 p-7">
            <div className="flex items-center gap-3">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-winter-teal text-white">
                <Smartphone className="h-5 w-5" />
              </span>
              <div>
                <h3 className="text-lg font-bold text-winter-navy">
                  {isHindi ? 'बुजुर्गों के लिए (चेक-इन ऐप)' : 'For Elders (Dedicated Check-In Link)'}
                </h3>
                <p className="text-xs text-winter-slate">
                  {isHindi
                    ? 'इंस्टॉल करने योग्य सरल मोबाइल इंटरफ़ेस'
                    : 'Installable mobile PWA experience'}
                </p>
              </div>
            </div>
            <ul className="mt-5 space-y-2.5 text-sm text-winter-slate">
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-winter-teal" />
                {isHindi
                  ? 'बड़ा, पढ़ने में आसान बटन — कोई लॉग इन झंझट नहीं'
                  : 'Large, high-contrast tap-to-speak interface with no login friction'}
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-winter-teal" />
                {isHindi
                  ? 'प्रोफ़ाइल बनने के बाद परिवार पोर्टल से लिंक साझा करें'
                  : 'Generate and share a private elder link right after creating a profile'}
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-winter-teal" />
                {isHindi
                  ? 'गंभीर लक्षणों पर तुरंत 112 कॉल बटन'
                  : 'Instant 112 emergency call button if critical symptoms are detected'}
              </li>
            </ul>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200/80 bg-white/80 py-6">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 text-xs text-winter-slate sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <p className="flex items-center gap-1.5">
            <ShieldAlert className="h-4 w-4 shrink-0 text-winter-teal" />
            {t.disclaimer}
          </p>
          <p className="font-medium text-slate-500">{t.privacyNotice}</p>
        </div>
      </footer>
    </div>
  );
};
