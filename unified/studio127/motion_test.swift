import Foundation
@main struct StudioMotionChecks {
    static func main() {
        let hidden=StudioMotionPose.entry(0)
        let jump=StudioMotionPose.entry(0.48)
        let peak=StudioMotionPose.entry(0.67)
        let grip=StudioMotionPose.entry(0.83)
        let settled=StudioMotionPose.entry(1.06)
        precondition(StudioMotionPose.visibleHeight(canvasHeight:76,artHeight:46,clipHeight:49,pose:hidden)==0)
        precondition(jump.offset<0 && peak.offset<jump.offset && grip.offset>peak.offset)
        precondition(StudioMotionPose.visibleHeight(canvasHeight:76,artHeight:46,clipHeight:49,pose:peak)>40)
        precondition(settled == .rest && StudioMotionPose.entry(5) == .rest)
        let left=StudioMotionPose.idle(0.39,direction:-1)
        let right=StudioMotionPose.idle(0.39,direction:1)
        precondition(left.lean<0 && right.lean>0 && left.offset==right.offset)
        precondition(StudioMotionPose.headWeight(at:0)==1 && StudioMotionPose.headWeight(at:0.95)==0)
        precondition(StudioMotionPose.idle(1.68,direction:1) == .rest)
        for i in 0...200 {
            let p=StudioMotionPose.entry(Double(i)/100)
            precondition(p.offset.isFinite && p.stretchX>0 && p.stretchY>0)
        }
        print("PASS: lower-hidden, climb, overshoot, grip, anchored head, alternating idle, settled motion")
    }
}
