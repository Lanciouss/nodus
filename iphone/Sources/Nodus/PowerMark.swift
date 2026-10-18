#if os(iOS)
import SwiftUI

struct PowerMark: View {
    var color: Color

    var body: some View {
        Canvas { context, size in
            context.scaleBy(x: size.width / 160, y: size.height / 160)
            var outline = Path()
            outline.addArc(center: CGPoint(x: 80, y: 80), radius: 63,
                           startAngle: .degrees(115.4), endAngle: .degrees(424.6), clockwise: false)
            outline.move(to: CGPoint(x: 65, y: 47))
            outline.addLine(to: CGPoint(x: 65, y: 60))
            outline.move(to: CGPoint(x: 95, y: 47))
            outline.addLine(to: CGPoint(x: 95, y: 60))
            outline.move(to: CGPoint(x: 80, y: 105))
            outline.addLine(to: CGPoint(x: 80, y: 115))
            outline.addCurve(to: CGPoint(x: 107, y: 137), control1: CGPoint(x: 80, y: 136), control2: CGPoint(x: 91, y: 144))
            context.stroke(outline, with: .color(color), style: StrokeStyle(lineWidth: 10, lineCap: .round))
            var plug = Path()
            plug.move(to: CGPoint(x: 55, y: 68))
            plug.addLine(to: CGPoint(x: 105, y: 68))
            plug.addLine(to: CGPoint(x: 105, y: 85))
            plug.addCurve(to: CGPoint(x: 80, y: 109), control1: CGPoint(x: 105, y: 102), control2: CGPoint(x: 96, y: 109))
            plug.addCurve(to: CGPoint(x: 55, y: 85), control1: CGPoint(x: 64, y: 109), control2: CGPoint(x: 55, y: 102))
            plug.closeSubpath()
            context.fill(plug, with: .color(color))
        }
    }
}
#endif
