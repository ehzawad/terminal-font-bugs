// pieces FONT.ttf [WEIGHT] < lines > jsonl    What macOS makes of every line in Terminal (SF Mono, then the Bangla font behind it): [is Bangla font, glyph, character, advance, x, y] in thousandths of the text size
import AppKit
import CoreText
let a=CommandLine.arguments, fd="/System/Applications/Utilities/Terminal.app/Contents/Resources/Fonts/"; CTFontManagerRegisterFontsForURL(URL(fileURLWithPath:fd+"SFMono-Terminal.ttf") as CFURL,.process,nil)
var bd=(CTFontManagerCreateFontDescriptorsFromURL(URL(fileURLWithPath:a[1]) as CFURL) as! [NSFontDescriptor])[0]
if a.count>2{ bd=CTFontDescriptorCreateCopyWithAttributes(bd,[kCTFontVariationAttribute:[0x77676874:Double(a[2])!,0x77647468:100.0]] as CFDictionary) as NSFontDescriptor }
let base=NSFont(name:"SFMonoTerminal-Light",size:1000)!, font=NSFont(descriptor:base.fontDescriptor.addingAttributes([.cascadeList:[bd]]),size:1000)!
while let l=readLine(strippingNewline:true){ let line=CTLineCreateWithAttributedString(NSAttributedString(string:l,attributes:[.font:font])); var o=[String]()
  for r in CTLineGetGlyphRuns(line) as! [CTRun]{ let n=CTRunGetGlyphCount(r); var g=[CGGlyph](repeating:0,count:n),d=[CGSize](repeating:.zero,count:n),ix=[CFIndex](repeating:0,count:n),p=[CGPoint](repeating:.zero,count:n)
    CTRunGetGlyphs(r,CFRangeMake(0,0),&g); CTRunGetAdvances(r,CFRangeMake(0,0),&d); CTRunGetStringIndices(r,CFRangeMake(0,0),&ix); CTRunGetPositions(r,CFRangeMake(0,0),&p)
    let f=CTFontCopyPostScriptName((CTRunGetAttributes(r) as NSDictionary)[kCTFontAttributeName] as! CTFont) as String; var x=p.first?.x ?? 0
    for i in 0..<n{ o.append("[\(f.hasPrefix("SFMono") ? 0:1),\(g[i]),\(ix[i]),\(d[i].width),\(p[i].x-x),\(p[i].y)]"); x+=d[i].width } }
  print("["+o.joined(separator:",")+"]") }
