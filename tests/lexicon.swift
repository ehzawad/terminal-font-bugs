// lexicon OUT.txt [SECONDS] : real Bangla words from the list macOS takes its typing suggestions from, found by asking for the words behind ever longer beginnings. Test text that nobody here chose; it stays on this Mac.
// Left out: what is a slip of the keyboard, not a spelling (two vowel signs on one letter, a vowel sign on a whole vowel). া + ে for ো stays in: old text turned into Unicode is full of it.
import AppKit
let a=CommandLine.arguments, c=NSSpellChecker.shared, end=Date().addingTimeInterval(a.count>2 ? Double(a[2])! : 45)
let letters=("কখগঘঙচছজঝঞটঠডঢণতথদধনপফবভমযরলশষসহ"+"অআইঈউঊঋএঐওঔ").map{String($0)}, signs=["া","ি","ী","ু","ূ","ৃ","ে","ৈ","ো","ৌ","্","ং","ঃ","ঁ"]
let slip=try! NSRegularExpression(pattern:"[\u{985}-\u{994}\u{9ce}\u{982}][\u{9be}-\u{9cc}]|(?!\u{9be}\u{9c7})[\u{9be}-\u{9cc}][\u{9be}-\u{9cc}]|\u{9cd}\u{9b0}\u{9cd}\u{9b0}")
var words=Set<String>(), queue=letters, asked=Set(letters), i=0
while i<queue.count, Date()<end{ autoreleasepool{ let p=queue[i]; i+=1
  let r=c.completions(forPartialWordRange:NSRange(location:0,length:(p as NSString).length),in:p,language:"bn",inSpellDocumentWithTag:0) ?? []
  for w in r where w.unicodeScalars.contains(where:{(0x980...0x9ff).contains($0.value)}) && slip.firstMatch(in:w,range:NSRange(location:0,length:(w as NSString).length))==nil{ words.insert(w) }
  if r.count>=20{ for s in signs+letters where asked.insert(p+s).inserted{ queue.append(p+s) } } } }      // a full answer: there may be more behind it
// five words to a row, with the punctuation of running text between them
let marks=[" "," "," ",", "," ","? "," ","। "," ",", "," (",") ","! ","-","; "]; var out="", n=0
func mix(_ w:String)->UInt64{ w.utf8.reduce(14695981039346656037){ ($0 ^ UInt64($1)) &* 1099511628211 } }      // the same order every time, but mixed
for w in words.sorted(by:{ (mix($0),$0)<(mix($1),$1) }){ n+=1; out+=w+(n%5==0 ? "\n":marks[n%marks.count]) }
try! out.write(toFile:a[1],atomically:true,encoding:.utf8); FileHandle.standardError.write("\(words.count) words from the word list of macOS\n".data(using:.utf8)!)
