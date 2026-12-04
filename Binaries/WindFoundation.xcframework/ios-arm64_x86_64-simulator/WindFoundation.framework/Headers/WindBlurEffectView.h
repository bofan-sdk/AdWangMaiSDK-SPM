#import <UIKit/UIKit.h>

NS_ASSUME_NONNULL_BEGIN

/// 安全的可调模糊视图，基于 UIViewPropertyAnimator 实现
/// 使用 UIKit 公开 API（UIVisualEffectView + UIViewPropertyAnimator）实现，
/// 不依赖任何私有接口，App Store 审核安全。
@interface WindBlurEffectView : UIView

/// 模糊半径（>= 0），参考范围 0 ~ 40，0 表示无模糊，越大越糊。默认 20。
/// 内部映射为 fractionComplete = min(1, blurRadius / 40)
@property (nonatomic, assign) CGFloat blurRadius;

/// 模糊效果样式，默认 UIBlurEffectStyleDark。修改会重建 animator。
@property (nonatomic, assign) UIBlurEffectStyle blurStyle;

/// 染色颜色，nil 表示不染色。默认 nil。
@property (nonatomic, strong, nullable) UIColor *colorTint;

/// 染色透明度（0 ~ 1），仅当 colorTint 非 nil 时生效。默认 0.2。
@property (nonatomic, assign) CGFloat colorTintAlpha;

@end

NS_ASSUME_NONNULL_END
