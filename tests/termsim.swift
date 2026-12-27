// termsim out.png size textfile [banglafont.ttf ...]   Draws each line exactly as Terminal.app 489.11 lays it out (SF Mono + cascade font).
import AppKit
import CoreText
let a=CommandLine.arguments, size=CGFloat(Double(a[2])!), lines=try! String(contentsOfFile:a[3],encoding:.utf8).split(separator:"\n",omittingEmptySubsequences:false).map(String.init)
let fd="/System/Applications/Utilities/Terminal.app/Contents/Resources/Fonts/"; CTFontManagerRegisterFontsForURL(URL(fileURLWithPath:fd+"SFMono-Terminal.ttf") as CFURL,.process,nil)
func w(_ u:UInt32)->Int{ guard let s=Unicode.Scalar(u) else{return 0}; let g=s.properties.generalCategory; return g == .nonspacingMark || (0x2066...0x2069).contains(u) ? 0:1 }
func layout(_ str:String,_ font:NSFont,_ cw:CGFloat)->[(CTFont,CGGlyph,CGFloat)]{
  let u=Array(str.utf16); if u.isEmpty{return []}; let line=CTLineCreateWithAttributedString(NSAttributedString(string:str,attributes:[.font:font])); var G=[(CTFont,CGGlyph,Int,CGFloat)]()
  for r in CTLineGetGlyphRuns(line) as! [CTRun]{ let n=CTRunGetGlyphCount(r); var g=[CGGlyph](repeating:0,count:n),d=[CGSize](repeating:.zero,count:n),ix=[CFIndex](repeating:0,count:n); CTRunGetGlyphs(r,CFRangeMake(0,0),&g);CTRunGetAdvances(r,CFRangeMake(0,0),&d);CTRunGetStringIndices(r,CFRangeMake(0,0),&ix); let f=(CTRunGetAttributes(r) as NSDictionary)[kCTFontAttributeName] as! CTFont; for i in 0..<n{G.append((f,g[i],ix[i],d[i].width))} }
  let n=G.count; func cells(_ i:Int)->Int{let s=G[i].2,e=i+1<n ? G[i+1].2:u.count; return s>=e ? 0:u[s..<e].reduce(0){$0+w(UInt32($1))}}
  var adv=G.map{$0.3}; var carry:Float=0
  if n>1{for i in 1..<n{let g=i-1,c=cells(g),x=cells(i); if c != 0{ if x != 0{adv[g]=cw*CGFloat(c)}else{carry=Float(CGFloat(c)*cw-adv[g])} }else if x != 0{adv[g]=CGFloat(carry)}else{carry=Float(CGFloat(carry)-adv[g])} }}
  adv[n-1]=CGFloat(cells(n-1))*cw; return (0..<n).map{(G[$0].0,G[$0].1,adv[$0])}
}
var fonts:[NSFont?]=[nil]; if a.count>4{fonts=a[4...].map{p in let d=(CTFontManagerCreateFontDescriptorsFromURL(URL(fileURLWithPath:p) as CFURL) as! [NSFontDescriptor])[0]; return NSFont(descriptor:NSFont(name:"SFMonoTerminal-Light",size:size)!.fontDescriptor.addingAttributes([.cascadeList:[d]]),size:size)}}
let base=NSFont(name:"SFMonoTerminal-Light",size:size)!, cw=base.maximumAdvancement.width, lh=ceil(size*1.1667), S:CGFloat=2
let cols=lines.map{$0.unicodeScalars.reduce(0){$0+w($1.value)}}.max()!+7; let W=Int(CGFloat(cols)*cw*S), H=Int(lh*S)*lines.count*fonts.count+8*fonts.count
let c=CGContext(data:nil,width:W,height:H,bitsPerComponent:8,bytesPerRow:0,space:CGColorSpace(name:CGColorSpace.sRGB)!,bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!
c.setFillColor(CGColor(red:0.16,green:0.17,blue:0.22,alpha:1)); c.fill(CGRect(x:0,y:0,width:W,height:H)); c.scaleBy(x:S,y:S); var y=CGFloat(H)/S
for f in fonts{ for l in lines{ y-=lh; var x=cw*0.5; let b=y+size*0.2412; c.setFillColor(CGColor(gray:0.92,alpha:1)); for (ct,g,ad) in layout(l,f ?? base,cw){var gg=g,p=CGPoint(x:x,y:b);CTFontDrawGlyphs(ct,&gg,&p,1,c);x+=ad} }; y-=8/S; c.setFillColor(CGColor(red:0.8,green:0.4,blue:0.2,alpha:1)); c.fill(CGRect(x:0,y:y+2/S,width:CGFloat(W)/S,height:2/S)) }
try! NSBitmapImageRep(cgImage:c.makeImage()!).representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:a[1])); print("cells",cols,"image",W,"x",H)
