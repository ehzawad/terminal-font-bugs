"""Which Bangla syllables get their own glyph, and how many terminal cells each one occupies."""
import unicodedata
H='\u09cd'; NUKTA='\u09bc'; CB='\u0981'; ZWJ='\u200d'; ZWNJ='\u200c'
CONS='কখগঘঙচছজঝঞটঠডঢণতথদধনপফবভমযরলশষসহ'
NUK=['ড'+NUKTA,'ঢ'+NUKTA,'য'+NUKTA]                       # canonical (decomposed) spelling of ড় ঢ় য়
DOTTED=[c+NUKTA for c in CONS if c+NUKTA not in NUK]        # a dot under any other letter
LOAN='জফকখগ'                                                # the ones really in use: জ় ফ় ক় খ় গ় in the spelling of West Bengal and in careful loan words; the first two also as the last letter of a conjunct (গল্ফ়, ব্রোঞ্জ়)
COMPOSED={'ড'+NUKTA:'\u09dc','ঢ'+NUKTA:'\u09dd','য'+NUKTA:'\u09df'}
ASSAMESE='ৰৱ'
VOWELS=['','া','ি','ী','ু','ূ','ৃ','ে','ৈ','ো','ৌ']
SPLIT={'ো':'ে\u09be','ৌ':'ে\u09d7'}                          # decomposed two-part vowels (one more cell)
INDEP='অআইঈউঊঋএঐওঔ'
# attested conjuncts (standard Bangla inventory plus common loan-word clusters)
CONJ='''ক্ক ক্ট ক্ট্র ক্ত ক্ত্র ক্ব ক্ম ক্য ক্র ক্ল ক্ষ ক্ষ্ণ ক্ষ্ব ক্ষ্ম ক্ষ্ম্য ক্ষ্য ক্স ক্ন ক্ত্য ক্ষ্র ক্র্য ক্শ
খ্য খ্র গ্ণ গ্ধ গ্ধ্য গ্ধ্র গ্ন গ্ন্য গ্ব গ্ম গ্য গ্র গ্র্য গ্ল গ্গ গ্দ ঘ্ন ঘ্য ঘ্র ঙ্ক ঙ্ক্ত ঙ্ক্য ঙ্ক্ষ ঙ্খ ঙ্গ ঙ্গ্য ঙ্ঘ ঙ্ঘ্য ঙ্ঘ্র ঙ্ম ঙ্ক্র ঙ্গ্র ঙ্গ্ল ঙ্খ্য ঙ্ক্ল
চ্চ চ্ছ চ্ছ্ব চ্ছ্র চ্ঞ চ্ব চ্য চ্ছ্য জ্জ জ্জ্ব জ্ঝ জ্ঞ জ্ব জ্য জ্র জ্জ্য ঞ্চ ঞ্ছ ঞ্জ ঞ্ঝ ঞ্চ্য ঞ্জ্য
ট্ট ট্ব ট্ম ট্য ট্র ট্ট্র ট্স ড্ড ড্ব ড্য ড্র ড্ড্য ড্ম ঢ্য ঢ্র ঠ্য ণ্ট ণ্ঠ ণ্ঠ্য ণ্ড ণ্ড্য ণ্ড্র ণ্ঢ ণ্ণ ণ্ব ণ্ম ণ্য ণ্ট্য
ত্ত ত্ত্র ত্ত্ব ত্ত্য ত্থ ত্ন ত্ব ত্ম ত্ম্য ত্য ত্র ত্র্য ত্থ্য ত্ন্য ত্ব্য থ্ব থ্য থ্র দ্গ দ্ঘ দ্দ দ্দ্ব দ্ধ দ্ব দ্ভ দ্ভ্র দ্ম দ্য দ্র দ্র্য দ্ধ্ব দ্ধ্য দ্ধ্র দ্ব্য দ্ন
ধ্ন ধ্ব ধ্ম ধ্য ধ্র ন্ট ন্ট্র ন্ঠ ন্ড ন্ড্র ন্ত ন্ত্ব ন্ত্য ন্ত্র ন্ত্র্য ন্থ ন্থ্র ন্দ ন্দ্য ন্দ্ব ন্দ্র ন্ধ ন্ধ্য ন্ধ্র ন্ন ন্ব ন্ম ন্য ন্স ন্ন্য ন্ড্য ন্ট্য ন্জ ন্হ ন্ফ ন্ক ন্গ ন্চ ন্ল ন্র
প্ট প্ত প্ন প্প প্য প্র প্র্য প্ল প্স প্ত্য প্ম প্ল্য ফ্র ফ্ল ফ্ট ফ্ত ফ্য ফ্স ফ্ফ ব্জ ব্দ ব্ধ ব্ব ব্য ব্র ব্ল ব্ড ব্ভ ব্ন ব্দ্য ব্স ভ্ব ভ্য ভ্র ভ্ল
ম্ন ম্প ম্প্র ম্ফ ম্ব ম্ব্র ম্ভ ম্ভ্র ম্ম ম্য ম্র ম্ল ম্প্য ম্ভ্য ম্ব্য ম্প্ল ম্ত ম্দ ম্স য্য
ল্ক ল্ক্য ল্গ ল্ট ল্ড ল্প ল্ফ ল্ব ল্ভ ল্ম ল্য ল্ল ল্ধ ল্ত ল্দ ল্স ল্ট্র ল্গ্য ল্প্য ল্ল্য ল্জ ল্চ ল্হ
শ্চ শ্ছ শ্ন শ্ব শ্ম শ্য শ্র শ্ল শ্ক শ্ত শ্চ্য শ্র্য শ্ট শ্প ষ্ক ষ্ক্ব ষ্ক্র ষ্ট ষ্ট্য ষ্ট্র ষ্ঠ ষ্ঠ্য ষ্ণ ষ্ণ্ব ষ্প ষ্প্র ষ্ফ ষ্ব ষ্ম ষ্য ষ্ঠ্র ষ্ক্য ষ্ণ্য
স্ক স্ক্র স্খ স্ট স্ট্র স্ত স্ত্ব স্ত্য স্ত্র স্থ স্থ্য স্ন স্ন্য স্প স্প্র স্প্ল স্ফ স্ব স্ম স্য স্র স্ল স্স স্ক্ল স্ট্য স্ত্র্য স্প্য স্ড স্দ স্ফ্র স্জ স্হ
হ্ণ হ্ন হ্ব হ্ম হ্য হ্র হ্ল হ্ম্য হ্ত'''.split()
CONJ+=[n+H+c for n in NUK for c in 'যগ'] if False else ['ড'+NUKTA+H+'গ','ড'+NUKTA+H+'য','য'+NUKTA+H+'য']
REPH_ON=list(CONS)+NUK[2:]+'''ক্য খ্য গ্য ঘ্য চ্য জ্য ণ্য ত্য থ্য ধ্য ন্য প্য ব্য ভ্য ম্য ল্য শ্য ষ্য হ্য ঢ্য দ্য ড্য ট্য স্য গ্র ত্র দ্র ট্র প্র ভ্র ঘ্র দ্ব ধ্ব শ্ব ত্ত ত্ত্ব দ্ধ জ্জ জ্ঞ ম্ম ব্ব ঙ্গ ঙ্ক ষ্ট ষ্ণ ষ্ম শ্ম ধ্ম ক্ষ চ্চ চ্ছ ণ্ণ ন্ন ল্ল ক্ত স্ট স্ত ল্ড ল্ক ক্ট ব্দ ন্ত স্ব ক্স ত্ম গ্ব ক্ষ্য ক্র'''.split()
# clusters found in real text (loan words, compounds) that the standard inventory leaves out
CONJ+='''ক্ল্য ক্ষ্ণ্য ক্স্ট ক্স্ট্র গ্ভ্র গ্ল্য ঙ্ক্ষ্য জ্ল ঞ্জ্ঞ ট্র্য ট্ল ড্র্য ত্ক ত্ক্ষ ত্খ ত্প ত্ফ ত্স দ্গ্র দ্দ্য ন্থ্য ন্স্ট ফ্র্য ফ্ল্য ব্র্য ব্ল্য ভ্ড ম্স্ক
র্ট্স র্দ্র্য র্স্ক স্ক্য স্ক্র্য স্ট্র্য স্ল্য খ্ব ঘ্ব ঘ্ল ঙ্ব ঙ্য ঙ্র চ্ন চ্র ছ্ব ছ্য ছ্র ঝ্ব ঝ্য ঝ্র ঞ্ব ঞ্য ঞ্র ঠ্ব ঠ্র ড্গ ঢ্ব ঢ্ম ণ্ন ণ্র ত্ল ন্ঢ প্ঢ প্ব ফ্ব ব্ঝ ব্ঢ ম্থ য্ব য্র ল্ঘ ল্ঢ ল্র শ্ঢ ষ্র স্ঢ'''.split()
# old spelling with a doubled letter after reph (দুর্দ্দশা, আচার্য্য), and loan words written with every hasanta (ইন্স্যুরেন্স, চার্ল্স, ইন্স্পেক্টর)
REPH_ON+='ক্ক গ্গ জ্জ্য ত্ত্য ত্ত্র দ্দ দ্ধ্ব প্প ম্ম্য য্য ষ্ণ্য ষ্ট্য ল্স ন্স ম্স প্স থ্র ড্র স্ট্র'.split()+list(ASSAMESE)
CONJ+='''ন্স্য ন্স্ট্র ন্স্ট্য ন্স্প ন্স্প্র ন্স্প্ল ন্স্ফ ন্স্ক ন্স্ক্র ন্স্ল ন্স্ম ন্স্ত ন্স্থ ক্স্য ক্স্প ক্স্প্র ক্স্প্ল ক্স্ক ক্স্ক্ল ক্স্ক্র ক্স্ট্য
স্প্ল্য স্ম্য ঘ্র্য ত্ত্র্য থ্র্য ল্ড্র ল্ফ্র ল্ব্র ণ্ট্র ক্ত্ব ষ্ম্য ম্ব্র্য ক্ট্য'''.split()+[c+NUKTA+H+x for c in LOAN for x in 'যর']
REPH_ON+=[c+NUKTA for c in LOAN]
# reph over two letters in names and loan words (বার্ন্ড, বার্ক্লে, আর্ন্স্ট, কার্ল্টন, কার্ফ্যু) and in the old spelling গবর্ন্মেণ্ট
REPH_ON+='ক্ল গ্ল প্ল ব্ল ন্ট ন্ড ন্স্ট ল্ট স্প ফ্য ন্ম ণ্ম'.split()
# what phonetic keyboards make of loan words (এক্স্রে, বেল্গ্রেড, কাল্প্রিট, ফুল্ক্রাম, কন্ক্রিট, রাশ্ট্র, ডিপার্ট্মেন্ট), and more of the old spelling (নির্জ্ঝর, গর্ব্ভ, সামর্ত্থ্য, দুর্ব্ব্যবহার, অন্তর্স্থ)
CONJ+='ক্স্র ল্গ্র ল্প্র ল্ক্র ন্ক্র শ্ট্র গ্গ্র'.split(); REPH_ON+='ট্ম জ্ঝ ব্ভ ব্ব্য ত্থ ত্থ্য স্থ'.split()
# reph over a word that begins with two letters (নির্ব্রণ, পুনর্জ্বলন, অন্তর্জ্বালা, নির্হ্রাদ, নির্ঘ্ন), more of the old spelling (দুর্জ্জ্ঞেয়, নির্জ্জ্বল, প্রাদুর্দ্ভাব), and loan words (সর্ফ্রাজ, ফার্ন্দান্দো, পার্স্নাল)
REPH_ON+='ব্র জ্ব হ্র ঘ্ন ম্ল স্র শ্র স্ম জ্জ্ব জ্জ্ঞ দ্ভ ন্ধ ন্দ ফ্র স্ন স্ল'.split()
# any conjunct can take ্য: বহ্ন্যুৎসব, তন্ব্যঙ্গী, কন্ট্র্যাক্ট, কনসাল্ট্যান্ট, শৌভ্র্য. Those not listed above are rare, so they come without the rarest signs (see signs)
YA=[c+H+'য' for c in CONJ if c[-1]!='য' and c+H+'য' not in CONJ]
JOINER=[1]                                                 # columns of an invisible joiner: 1 in Terminal on the Mac, 0 on Linux
def width(s): return sum(JOINER[0] if ch in ZWJ+ZWNJ else unicodedata.category(ch)!='Mn' for ch in s)      # otherwise exactly Terminal's (and glibc's) rule
def inventory():
    """-> list of consonant bases in canonical spelling (single letters first)"""
    b=list(CONS)+NUK+DOTTED+list(ASSAMESE)+CONJ+YA+['র'+H+x for x in REPH_ON]
    b+=[x+NUKTA for x in b if H in x and x[-1] in LOAN[:2]]
    b+=['র'+ZWJ+H+'য','র'+H+ZWJ+'য']                         # র‍্য as in র‍্যাব, both spellings in use
    seen=set(); return [x for x in b if not(x in seen or seen.add(x))]
def signs(b):
    """[(vowel sign, chandrabindu)] a base is known with"""
    return [(v,m) for v in VOWELS for m in('',CB) if not m or b not in YA or v in('','া')]
if __name__=='__main__':
    inv=inventory(); print(len(inv),'bases'); print(max(width(x) for x in inv),'max cells')
