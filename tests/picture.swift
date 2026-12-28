// picture OUT.png FONT.ttf LINE...   The picture in the README: the lines as Terminal.app 489.11 lays them out, first with what macOS uses by itself, then with FONT.
import AppKit
import CoreText
let a=CommandLine.arguments, lines=Array(a[3...]), size:CGFloat=22, S:CGFloat=2
CTFontManagerRegisterFontsForURL(URL(fileURLWithPath:"/System/Applications/Utilities/Terminal.app/Contents/Resources/Fonts/SFMono-Terminal.ttf") as CFURL,.process,nil)
let base=NSFont(name:"SFMonoTerminal-Light",size:size)!, bd=(CTFontManagerCreateFontDescriptorsFromURL(URL(fileURLWithPath:a[2]) as CFURL) as! [NSFontDescriptor])[0]
let ours=NSFont(descriptor:base.fontDescriptor.addingAttributes([.cascadeList:[bd]]),size:size)!, cw=base.maximumAdvancement.width
func columns(_ u:UInt16)->Int{ Unicode.Scalar(u).map{$0.properties.generalCategory == .nonspacingMark} ?? false ? 0:1 }
/// Terminal's own arithmetic: which place every glyph gets
func layout(_ text:String,_ font:NSFont)->[(CTFont,CGGlyph,CGPoint)]{
  let u=Array(text.utf16), line=CTLineCreateWithAttributedString(NSAttributedString(string:text,attributes:[.font:font])); var G=[(CTFont,CGGlyph,Int,CGFloat,CGPoint)]()
  for r in CTLineGetGlyphRuns(line) as! [CTRun]{ let n=CTRunGetGlyphCount(r); var g=[CGGlyph](repeating:0,count:n),d=[CGSize](repeating:.zero,count:n),ix=[CFIndex](repeating:0,count:n),p=[CGPoint](repeating:.zero,count:n)
    CTRunGetGlyphs(r,CFRangeMake(0,0),&g); CTRunGetAdvances(r,CFRangeMake(0,0),&d); CTRunGetStringIndices(r,CFRangeMake(0,0),&ix); CTRunGetPositions(r,CFRangeMake(0,0),&p)
    var x=p.first?.x ?? 0; let f=(CTRunGetAttributes(r) as NSDictionary)[kCTFontAttributeName] as! CTFont; for i in 0..<n{ G.append((f,g[i],ix[i],d[i].width,CGPoint(x:p[i].x-x,y:p[i].y))); x+=d[i].width } }
  let n=G.count; func cells(_ i:Int)->Int{ let s=G[i].2, e=i+1<n ? G[i+1].2:u.count; return s>=e ? 0:u[s..<e].reduce(0){$0+columns($1)} }
  var adv=G.map{$0.3}, rem:CGFloat=0
  for i in 0..<max(0,n-1){ let c=CGFloat(cells(i)); if cells(i+1) != 0{ adv[i]=c != 0 ? cw*c:rem }else{ rem=c != 0 ? cw*c-adv[i]:rem-adv[i] } }
  var x:CGFloat=0; return (0..<n).map{ let q=(G[$0].0,G[$0].1,CGPoint(x:x+G[$0].4.x,y:G[$0].4.y)); x+=adv[$0]; return q }
}
let widest=lines.map{$0.utf16.reduce(0){$0+columns($1)}}.max()!, lh=ceil(size*1.42), pad:CGFloat=12, head:CGFloat=34, panel=lh*CGFloat(lines.count)+14, W=CGFloat(widest)*cw+4*pad, H=2*(panel+head)+pad
let c=CGContext(data:nil,width:Int(W*S),height:Int(H*S),bitsPerComponent:8,bytesPerRow:0,space:CGColorSpace(name:CGColorSpace.sRGB)!,bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!; c.scaleBy(x:S,y:S)
c.setFillColor(CGColor(red:0.16,green:0.17,blue:0.21,alpha:1)); c.fill(CGRect(x:0,y:0,width:W,height:H)); var y=H
for (name,colour,font) in [("Before",NSColor(calibratedRed:1,green:0.53,blue:0.5,alpha:1),base),("After",NSColor(calibratedRed:0.55,green:0.9,blue:0.6,alpha:1),ours)]{
  y-=head; c.textMatrix = .identity; c.textPosition=CGPoint(x:pad,y:y+10); CTLineDraw(CTLineCreateWithAttributedString(NSAttributedString(string:name,attributes:[.font:NSFont.systemFont(ofSize:15,weight:.semibold),.foregroundColor:colour])),c)
  c.setFillColor(CGColor(red:0.21,green:0.225,blue:0.275,alpha:1)); c.fill(CGRect(x:pad,y:y-panel,width:W-2*pad,height:panel)); c.setFillColor(CGColor(gray:0.94,alpha:1)); c.textMatrix = .identity; c.textPosition = .zero; var b=y-size*1.17
  for l in lines{ for (f,g,p) in layout(l,font){ var gg=g,q=CGPoint(x:2*pad+p.x,y:b+p.y); CTFontDrawGlyphs(f,&gg,&q,1,c) }; b-=lh }
  y-=panel }
try! NSBitmapImageRep(cgImage:c.makeImage()!).representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:a[1])); print("picture",Int(W*S),"x",Int(H*S))
