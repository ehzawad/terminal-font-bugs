// gridcheck font.ttf file...   Lay every line out the way Terminal does and report anything that is off the grid, reordered, split or drawn by another font.
import AppKit
import CoreText
let a=CommandLine.arguments, fd="/System/Applications/Utilities/Terminal.app/Contents/Resources/Fonts/"; CTFontManagerRegisterFontsForURL(URL(fileURLWithPath:fd+"SFMono-Terminal.ttf") as CFURL,.process,nil)
let bd=(CTFontManagerCreateFontDescriptorsFromURL(URL(fileURLWithPath:a[1]) as CFURL) as! [NSFontDescriptor])[0]; let bname=bd.postscriptName!
let font=NSFont(descriptor:NSFont(name:"SFMonoTerminal-Light",size:18)!.fontDescriptor.addingAttributes([.cascadeList:[bd]]),size:18)!
func isMn(_ u:UInt32)->Bool{ Unicode.Scalar(u).map{$0.properties.generalCategory == .nonspacingMark} ?? false }
func w(_ u:UInt32)->Int{ isMn(u) ? 0:1 }
let H:UInt32=0x9cd
func cons(_ u:UInt32)->Bool{ (0x995...0x9b9).contains(u)||[0x9dc,0x9dd,0x9df,0x9f0,0x9f1].contains(u) }
func clusters(_ s:[UInt32])->[Range<Int>]{ // Bangla orthographic syllables
  var r=[Range<Int>](), i=0
  while i<s.count{ let b=i; i+=1; if cons(s[b]){ if i<s.count,s[i]==0x9bc{i+=1}
      while i<s.count{ var j=i; if s[j]==0x200d,j+1<s.count,s[j+1]==H{j+=1}; if s[j]==H{ j+=1; if j<s.count,s[j]==0x200c{i=j+1;break}; if j<s.count,s[j]==0x200d,j+1<s.count,cons(s[j+1]){j+=1}; if j<s.count,cons(s[j]){ j+=1; if j<s.count,s[j]==0x9bc{j+=1}; i=j; continue }; i=j }; break } }
    while i<s.count,(0x9be...0x9cc).contains(s[i])||s[i]==0x9d7||s[i]==0x981||(s[i]==H && !cons(s[b])){ i+=1; if s[i-1]==H,i<s.count,cons(s[i]){i+=1} }
    r.append(b..<i) }
  return r }
var lines=0,cl=0,split=[String:Int](),drift=0,rev=0,other=[String:Int]()
for f in a[2...]{ for raw in try! String(contentsOfFile:f,encoding:.utf8).split(separator:"\n"){ let str=raw.replacingOccurrences(of:"\u{1b}\\[[0-9;]*m",with:"",options:.regularExpression)
  let u=Array(str.utf16).map{UInt32($0)}; if u.isEmpty{continue}; lines+=1; let line=CTLineCreateWithAttributedString(NSAttributedString(string:str,attributes:[.font:font])); var ix=[Int](),nm=[String]()
  for r in CTLineGetGlyphRuns(line) as! [CTRun]{ let n=CTRunGetGlyphCount(r); var q=[CFIndex](repeating:0,count:n); CTRunGetStringIndices(r,CFRangeMake(0,0),&q); let p=CTFontCopyPostScriptName((CTRunGetAttributes(r) as NSDictionary)[kCTFontAttributeName] as! CTFont) as String; ix+=q; nm+=[String](repeating:p,count:n) }
  var bad=false; for i in 1..<max(1,ix.count) where ix[i]<ix[i-1]{bad=true}; if bad{rev+=1; print("REORDERED:",str)}
  var total=0; for i in 0..<ix.count{ let e=i+1<ix.count ? ix[i+1]:u.count; if e>ix[i]{total+=u[ix[i]..<e].reduce(0){$0+w($1)}} }; if total != u.reduce(0,{$0+w($1)}){drift+=1; print("DRIFT:",str)}
  for (i,n) in nm.enumerated() where n != bname && u[ix[i]]>0x7f && ix[i]<u.count{ other[String(utf16CodeUnits:[unichar(u[ix[i]])],count:1)+" by "+n,default:0]+=1 }
  let starts=Set(ix); for c in clusters(u) where u[c.lowerBound]>=0x980 && u[c.lowerBound]<=0x9ff && c.count>1{ cl+=1; if (c.lowerBound+1..<c.upperBound).contains(where:{starts.contains($0)}){ split[String(utf16CodeUnits:c.map{unichar(u[$0])},count:c.count),default:0]+=1 } } } }
print("lines",lines,"syllables",cl,"| lines off the grid:",drift,"| lines reordered:",rev,"| syllables not drawn as one piece:",split.values.reduce(0,+),"(\(split.count) different)")
print("split:",split.sorted{$0.value>$1.value}.prefix(120).map{"\($0.key)×\($0.value)"}.joined(separator:" ")); print("drawn by another font:",other.sorted{$0.value>$1.value}.prefix(20).map{"\($0.key)×\($0.value)"}.joined(separator:", "))
