import Foundation

/// A small 2D rig. Translation pulls the companion out of the tab; the
/// upper-body displacement is independent of the paws anchored to the rim.
struct StudioMotionPose: Equatable {
    var offset: Double
    var stretchX: Double
    var stretchY: Double
    var lean: Double
    var headStretch: Double
    static let rest = Self(offset:-27,stretchX:1,stretchY:1,lean:0,headStretch:0)

    private static func mix(_ a:Self,_ b:Self,_ t:Double)->Self {
        let u = max(0,min(1,t))
        let s = u*u*(3-2*u)
        func m(_ x:Double,_ y:Double)->Double { x+(y-x)*s }
        return Self(offset:m(a.offset,b.offset),stretchX:m(a.stretchX,b.stretchX),
                    stretchY:m(a.stretchY,b.stretchY),lean:m(a.lean,b.lean),
                    headStretch:m(a.headStretch,b.headStretch))
    }
    static let entryDuration:Double = 1.06
    static let idleDuration:Double = 1.68
    static func entry(_ elapsed:Double)->Self {
        let t=max(0,elapsed)
        let crouch=Self(offset:34,stretchX:1.10,stretchY:0.74,lean:-2,headStretch:0)
        let reach=Self(offset:-20,stretchX:0.91,stretchY:1.07,lean:-2.5,headStretch:0.04)
        let overshoot=Self(offset:-30,stretchX:0.97,stretchY:1.0,lean:2.0,headStretch:0.02)
        let grip=Self(offset:-24,stretchX:1.07,stretchY:0.94,lean:0.8,headStretch:-0.02)
        if t<0.10 {return crouch}
        if t<0.48 {return mix(crouch,reach,(t-0.10)/0.38)}
        if t<0.67 {return mix(reach,overshoot,(t-0.48)/0.19)}
        if t<0.83 {return mix(overshoot,grip,(t-0.67)/0.16)}
        return mix(grip,.rest,(t-0.83)/(entryDuration-0.83))
    }
    static func idle(_ elapsed:Double,direction:Double)->Self {
        let t=max(0,elapsed)
        let look=Self(offset:-27,stretchX:1.0,stretchY:1.0,lean:direction*4.0,headStretch:0.05)
        let nod=Self(offset:-26,stretchX:1.02,stretchY:0.96,lean:direction*1.5,headStretch:-0.045)
        let other=Self(offset:-27,stretchX:1.0,stretchY:1.0,lean:-direction*2.0,headStretch:0.02)
        if t<0.39 {return mix(.rest,look,t/0.39)}
        if t<0.70 {return mix(look,nod,(t-0.39)/0.31)}
        if t<1.14 {return mix(nod,other,(t-0.70)/0.44)}
        return mix(other,.rest,(t-1.14)/(idleDuration-1.14))
    }
    /// Upper rows lean more than the hands at the bottom. Smooth continuous
    /// weighting avoids moving the entire image like a sticker.
    static func headWeight(at normalizedY:Double)->Double {
        let x=max(0,min(1,1-normalizedY/0.80))
        return x*x*(3-2*x)
    }
    static func visibleHeight(canvasHeight:Double,artHeight:Double,clipHeight:Double,pose:Self)->Double {
        let height=artHeight*pose.stretchY
        let bottom=canvasHeight+pose.offset
        return max(0,min(clipHeight,bottom)-max(0,bottom-height))
    }
}
