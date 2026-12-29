import AppKit
import PDFKit

// 分镜坐标以页面左上角为原点，单位为 pt。先画的格子可被后面的格子覆盖。
let fm = FileManager.default
let script = try String(contentsOfFile:"分镜.txt",encoding:.utf8)
let title = String(script.split(separator:"\n").first!.split(separator:" ")[1])
let W=595.276, H=841.89
var media=CGRect(x:0,y:0,width:W,height:H)
try fm.createDirectory(atPath:"tmp/build/pdf",withIntermediateDirectories:true)
let url=URL(fileURLWithPath:"tmp/build/pdf/"+title+".pdf")
let pdf=CGContext(url as CFURL,mediaBox:&media,[kCGPDFContextTitle:title as CFString] as CFDictionary)!
let ink=0x1b2030, paper=0xfffaf0, gold=0xe7be77, red=0x9d3724
func color(_ n:Int)->NSColor {
 NSColor(srgbRed:Double(n>>16)/255,green:Double((n>>8)&255)/255,blue:Double(n&255)/255,alpha:1)
}
func rect(_ x:Double,_ y:Double,_ w:Double,_ h:Double,_ n:Int){
 color(n).setFill(); NSBezierPath(rect:CGRect(x:x,y:y,width:w,height:h)).fill()
}
func text(_ s:String,_ x:Double,_ y:Double,_ size:Double,_ col:Int=ink,_ face:String="PingFangSC-Semibold"){
 let a=NSAttributedString(string:s,attributes:[.font:NSFont(name:face,size:size)!,.foregroundColor:color(col)])
 let z=a.size()
 precondition(x>=z.width/2 && x+z.width/2<W && y>z.height/2 && y+z.height/2<H,s)
 a.draw(at:CGPoint(x:x-z.width/2,y:y-z.height/2))
}
func art(_ id:String,_ points:[CGPoint],_ fx:Double,_ fy:Double,_ zoom:Double){
 let path=NSBezierPath()
 path.move(to:points[0]);for pt in points.dropFirst(){path.line(to:pt)};path.close()
 let r=path.bounds
 precondition(zoom>=1 && media.contains(r),id)
 let src=URL(fileURLWithPath:"原画/"+id+".jpg")
 let im=CGImage(jpegDataProviderSource:CGDataProvider(url:src as CFURL)!,decode:nil,shouldInterpolate:true,intent:.defaultIntent)!
 let iw=Double(im.width),ih=Double(im.height),k=max(r.width/iw,r.height/ih)*zoom
 let w=iw*k,h=ih*k
 let x=max(r.maxX-w,min(r.minX,r.midX-w*fx)),y=max(r.maxY-h,min(r.minY,r.midY-h*fy))
 pdf.saveGState();path.addClip();pdf.translateBy(x:x,y:y+h);pdf.scaleBy(x:1,y:-1)
 pdf.draw(im,in:CGRect(x:0,y:0,width:w,height:h));pdf.restoreGState()
 color(paper).setStroke();path.lineWidth=4;path.stroke()
}
func balloon(_ x:Double,_ y:Double,_ tx:Double,_ ty:Double,_ s:String){
 let lines=s.components(separatedBy:"/")
 let a=Double(lines.map{$0.count}.max()!)*8.4+17,b=Double(lines.count)*11+14
 let r=CGRect(x:x-a,y:y-b,width:2*a,height:2*b)
 precondition(media.contains(r),s)
 let path=NSBezierPath(ovalIn:r)
 let angle=atan2((ty-y)/b,(tx-x)/a)
 func edge(_ d:Double)->CGPoint{CGPoint(x:x+a*cos(angle+d)*0.92,y:y+b*sin(angle+d)*0.92)}
 let tail=NSBezierPath(); tail.move(to:edge(-0.15));tail.line(to:CGPoint(x:tx,y:ty));tail.line(to:edge(0.15))
 color(ink).setStroke();NSColor.white.setFill()
 path.lineWidth=1.6;tail.lineWidth=1.6;path.fill();path.stroke();tail.stroke();tail.fill()
 for (i,t) in lines.enumerated(){text(t,x,y+(Double(i)-Double(lines.count-1)/2)*19,14.5)}
}
var pages=0
for raw in script.split(separator:"\n"){
 let f=raw.split(separator:" ").map(String.init)
 func n(_ i:Int)->Double{Double(f[i])!}
 switch f[0] {
 case "封面","页":
  if pages>0 {NSGraphicsContext.current=nil;pdf.endPDFPage()}
  pages+=1; pdf.beginPDFPage(nil);NSGraphicsContext.current=NSGraphicsContext(cgContext:pdf,flipped:true)
  pdf.translateBy(x:0,y:H);pdf.scaleBy(x:1,y:-1);rect(0,0,W,H,paper)
  if pages==1 {
   art(f[3],[CGPoint(x:28,y:28),CGPoint(x:567,y:28),CGPoint(x:567,y:665),CGPoint(x:28,y:665)],n(4),n(5),1)
   rect(30,662,535,150,ink);rect(30,662,535,3,gold)
   text(f[2],W/2,698,15,gold)
   text(title.map{String($0)}.joined(separator:" "),W/2,753,min(55,480/Double(title.count)/1.3),paper,"STSongti-SC-Black")
  } else {
   text(title,82,27,11,red);rect(143,27,310,0.65,0xcdbca3);text(f[1],513,27,11)
   text(String(format:"◆   %02d   ◆",pages),W/2,819,11,red)
  }
 case "格":
  let pts=f.dropFirst(5).map{p -> CGPoint in
   let xy=p.split(separator:",");return CGPoint(x:Double(xy[0])!,y:Double(xy[1])!)
  }
  precondition(pts.count>=3, String(raw));art(f[1],pts,n(2),n(3),n(4))
 case "话": balloon(n(1),n(2),n(3),n(4),f[6])
 case "叙":
  let lines=f[3].components(separatedBy:"/")
  let w=Double(lines.map{$0.count}.max()!)*14+24,h=Double(lines.count)*20+12
  precondition(n(1)+w<W && n(2)+h<H,String(raw))
  rect(n(1),n(2),w,h,ink);rect(n(1),n(2),3,h,gold)
  for (i,s) in lines.enumerated(){text(s,n(1)+w/2,n(2)+16+20*Double(i),14,paper,"Songti SC Bold")}
 case "声":
  pdf.saveGState();pdf.translateBy(x:n(1),y:n(2));pdf.rotate(by:n(3)*Double.pi/180)
  let a=NSAttributedString(string:f[5],attributes:[.font:NSFont(name:"STSongti-SC-Black",size:n(4))!,.strokeColor:color(ink),.strokeWidth:-2.5,.foregroundColor:color(paper)])
  let origin=CGPoint(x:-a.size().width/2,y:-a.size().height/2)
  let outline=NSMutableAttributedString(attributedString:a)
  outline.addAttribute(.strokeWidth,value:12,range:NSRange(location:0,length:a.length))
  outline.draw(at:origin);a.draw(at:origin);pdf.restoreGState()
 default: fatalError(String(raw))
 }
}
NSGraphicsContext.current=nil;pdf.endPDFPage();pdf.closePDF()
let doc=PDFDocument(url:url)!
precondition(doc.pageCount==pages)
try fm.createDirectory(atPath:"tmp/预览",withIntermediateDirectories:true)
for i in 0..<pages{
 let page=doc.page(at:i)!
 let bounds=page.bounds(for:.mediaBox)
 precondition(abs(bounds.height-H)<0.02 && abs(bounds.width-W)<0.02)
 let thumb=page.thumbnail(of:NSSize(width:900,height:1273),for:.mediaBox)
 try NSBitmapImageRep(data:thumb.tiffRepresentation!)!.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:String(format:"tmp/预览/%02d.png",i+1)))
}
print("A4 · \(pages) 页")
