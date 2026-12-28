// bench font.ttf rows.txt : time to lay out rows the way Terminal does (attributed string -> line -> runs, positions), without any output
import AppKit
import CoreText
let a=CommandLine.arguments; CTFontManagerRegisterFontsForURL(URL(fileURLWithPath:"/System/Applications/Utilities/Terminal.app/Contents/Resources/Fonts/SFMono-Terminal.ttf") as CFURL,.process,nil)
let bd=(CTFontManagerCreateFontDescriptorsFromURL(URL(fileURLWithPath:a[1]) as CFURL) as! [NSFontDescriptor])[0]
let font=NSFont(descriptor:NSFont(name:"SFMonoTerminal-Light",size:14)!.fontDescriptor.addingAttributes([.cascadeList:[bd]]),size:14)!
let rows=try! String(contentsOfFile:a[2],encoding:.utf8).split(separator:"\n").map(String.init); var n=0
func one(_ s:String){ autoreleasepool{ let l=CTLineCreateWithAttributedString(NSAttributedString(string:s,attributes:[.font:font])); for r in CTLineGetGlyphRuns(l) as! [CTRun]{ let k=CTRunGetGlyphCount(r); var d=[CGSize](repeating:.zero,count:k); CTRunGetAdvances(r,CFRangeMake(0,0),&d); n+=k } } }
one(rows[0]); let t=CFAbsoluteTimeGetCurrent(); for r in rows{ one(r) }; let e=CFAbsoluteTimeGetCurrent()-t
print(String(format:"%@  %.2f ms per row, %d glyphs per row",a[1],e/Double(rows.count)*1000,n/rows.count))
