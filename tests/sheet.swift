// sheet out.png size text.txt label=font.ttf ...   : every line as normal apps draw it (grey), then on Terminal's grid with each font
import AppKit
import CoreText
let a=CommandLine.arguments, size=CGFloat(Double(a[2])!), lines=try! String(contentsOfFile:a[3],encoding:.utf8).split(separator:"\n").map(String.init)
CTFontManagerRegisterFontsForURL(URL(fileURLWithPath:"/System/Applications/Utilities/Terminal.app/Contents/Resources/Fonts/SFMono-Terminal.ttf") as CFURL,.process,nil)
let base=NSFont(name:"SFMonoTerminal-Light",size:size)!, cw=base.maximumAdvancement.width, nat=NSFont.systemFont(ofSize:size,weight:.light), small=NSFont.systemFont(ofSize:size*0.5,weight:.medium)
let fonts:[(String,NSFont)]=a[4...].map{ let p=$0.split(separator:"=",maxSplits:1).map(String.init); let d=(CTFontManagerCreateFontDescriptorsFromURL(URL(fileURLWithPath:p[1]) as CFURL) as! [NSFontDescriptor])[0]; return (p[0],NSFont(descriptor:base.fontDescriptor.addingAttributes([.cascadeList:[d]]),size:size)!) }
func w(_ u:UInt16)->Int{ Unicode.Scalar(u).map{$0.properties.generalCategory == .nonspacingMark} ?? false ? 0:1 }
let cols=lines.map{$0.utf16.reduce(0){$0+w($1)}}.max()!+3, lh=size*1.36, gap=size*0.35, rows=CGFloat(fonts.count+1), W=Int(CGFloat(cols)*cw+size), H=Int((lh*rows+gap)*CGFloat(lines.count)+16)
let c=CGContext(data:nil,width:W,height:H,bitsPerComponent:8,bytesPerRow:0,space:CGColorSpace(name:CGColorSpace.sRGB)!,bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!; c.setFillColor(CGColor(red:0.15,green:0.16,blue:0.2,alpha:1)); c.fill(CGRect(x:0,y:0,width:W,height:H))
func put(_ s:String,_ f:NSFont,_ g:NSColor,_ x:CGFloat,_ y:CGFloat){ c.textMatrix = .identity; c.textPosition=CGPoint(x:x,y:y); CTLineDraw(CTLineCreateWithAttributedString(NSAttributedString(string:s,attributes:[.font:f,.foregroundColor:g])),c) }
let left=size*1.1; var y=CGFloat(H)-8
for l in lines{ y-=lh; put(l,nat,NSColor(white:0.55,alpha:1),left,y+size*0.38)
  for (name,f) in fonts{ y-=lh; let b=y+size*0.38; put(name,small,NSColor(red:0.55,green:0.75,blue:1,alpha:1),6,b); let u=Array(l.utf16); let line=CTLineCreateWithAttributedString(NSAttributedString(string:l,attributes:[.font:f]))
    var G=[(CTFont,CGGlyph,Int,CGFloat)](); for r in CTLineGetGlyphRuns(line) as! [CTRun]{ let n=CTRunGetGlyphCount(r); var g=[CGGlyph](repeating:0,count:n),ad=[CGSize](repeating:.zero,count:n),ix=[CFIndex](repeating:0,count:n); CTRunGetGlyphs(r,CFRangeMake(0,0),&g);CTRunGetAdvances(r,CFRangeMake(0,0),&ad);CTRunGetStringIndices(r,CFRangeMake(0,0),&ix); let ft=(CTRunGetAttributes(r) as NSDictionary)[kCTFontAttributeName] as! CTFont; for i in 0..<n{G.append((ft,g[i],ix[i],ad[i].width))} }
    let n=G.count; func cells(_ i:Int)->Int{let s=G[i].2,e=i+1<n ? G[i+1].2:u.count; return s>=e ? 0:u[s..<e].reduce(0){$0+w($1)}}
    var adv=G.map{$0.3},carry:CGFloat=0; if n>1{for i in 1..<n{let g=i-1,k=cells(g),x=cells(i); if k != 0{ if x != 0{adv[g]=cw*CGFloat(k)}else{carry=CGFloat(k)*cw-adv[g]} }else if x != 0{adv[g]=carry}else{carry-=adv[g]} }}
    var x=left; c.setFillColor(CGColor(gray:0.97,alpha:1)); for i in 0..<n{var gg=G[i].1,p=CGPoint(x:x,y:b); c.textMatrix = .identity; c.textPosition = .zero; CTFontDrawGlyphs(G[i].0,&gg,&p,1,c); x+=adv[i]} }
  y-=gap }
try! NSBitmapImageRep(cgImage:c.makeImage()!).representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:a[1])); print(W,H)
