// shape font.ttf < lines > jsonl    Shape every line as Terminal.app does (SF Mono with the Bangla font behind it). ESC[...m splits the line into colour runs.
import AppKit
import CoreText
let a=CommandLine.arguments, fd="/System/Applications/Utilities/Terminal.app/Contents/Resources/Fonts/"; CTFontManagerRegisterFontsForURL(URL(fileURLWithPath:fd+"SFMono-Terminal.ttf") as CFURL,.process,nil)
let bd=(CTFontManagerCreateFontDescriptorsFromURL(URL(fileURLWithPath:a[1]) as CFURL) as! [NSFontDescriptor])[0], bname=bd.postscriptName!
let font=NSFont(descriptor:NSFont(name:"SFMonoTerminal-Light",size:1000)!.fontDescriptor.addingAttributes([.cascadeList:[bd]]),size:1000)!
var out=""; func flush(){ FileHandle.standardOutput.write(out.data(using:.utf8)!); out="" }
while let raw=readLine(strippingNewline:true){ autoreleasepool{
  let s=NSMutableAttributedString(); var colour=0; var rest=Substring(raw)
  func add(_ t:Substring){ if !t.isEmpty{ s.append(NSAttributedString(string:String(t),attributes:[.font:font,.foregroundColor:NSColor(calibratedRed:CGFloat(colour%7)/7,green:CGFloat(colour%5)/5,blue:0.5,alpha:1)])) } }
  var u=Array(raw.utf16)[...]                                  // UTF-16, because Swift would glue a Bangla sign to the "m" before it
  while let e=u.firstIndex(of:27){ add(Substring(String(decoding:u[u.startIndex..<e],as:UTF16.self))); let m=u[e...].firstIndex(of:109) ?? u.index(before:u.endIndex); u=u[(m+1)...]; colour+=1 }
  rest=Substring(String(decoding:u,as:UTF16.self)); add(rest); let line=CTLineCreateWithAttributedString(s); var rs=[String]()
  for r in CTLineGetGlyphRuns(line) as! [CTRun]{ let n=CTRunGetGlyphCount(r); var g=[CGGlyph](repeating:0,count:n),d=[CGSize](repeating:.zero,count:n),ix=[CFIndex](repeating:0,count:n); CTRunGetGlyphs(r,CFRangeMake(0,0),&g);CTRunGetAdvances(r,CFRangeMake(0,0),&d);CTRunGetStringIndices(r,CFRangeMake(0,0),&ix)
    let f=CTFontCopyPostScriptName((CTRunGetAttributes(r) as NSDictionary)[kCTFontAttributeName] as! CTFont) as String
    rs.append("[\(f==bname ? 1:0),["+(0..<n).map{"[\(g[$0]),\(ix[$0]),\(d[$0].width)]"}.joined(separator:",")+"]]") }
  out+="["+rs.joined(separator:",")+"]\n"; if out.utf8.count>1<<20{flush()} } }
flush()
