#import <UIKit/UIKit.h>

NS_ASSUME_NONNULL_BEGIN

@class SigmobSDAnimatedImageView;
@class WindBlurEffectView;

@interface SigmobSDBlurBackgroundImageView : UIView

/// 前景图片视图（支持动画图片）
@property (nonatomic, strong, readonly) SigmobSDAnimatedImageView *foregroundImageView;

/// 是否启用高斯模糊背景（默认 YES，关闭后表现为普通图片视图）
/// @note 启用模糊背景会增加 GPU/内存开销（前景+背景双层渲染+模糊层），
/// 适合 Banner、全屏背景等少量关键位置使用；
/// 不建议在长列表中大规模使用，列表场景可设置 enableBlurBackground = NO 作为普通图片视图使用。
@property (nonatomic, assign) BOOL enableBlurBackground;

/// 模糊效果样式，默认 UIBlurEffectStyleDark
@property (nonatomic, assign) UIBlurEffectStyle blurStyle;

/// 模糊半径（>= 0），参考范围 0 ~ 40，0 表示无模糊，越大越糊。默认 20。
@property (nonatomic, assign) CGFloat blurRadius;

/// 模糊染色颜色，nil 表示不染色
@property (nonatomic, strong, nullable) UIColor *colorTint;

/// 模糊染色透明度，默认 0.2
@property (nonatomic, assign) CGFloat colorTintAlpha;

/// 前景视图的 contentMode（开启模糊时默认 AspectFit，关闭时默认 AspectFill）
@property (nonatomic, assign) UIViewContentMode foregroundContentMode;

#pragma mark - UIImageView Compatible API（转发到 foregroundImageView）

/// 设置/获取显示的图片（同时更新前景和背景）
@property (nonatomic, strong, nullable) UIImage *image;

/// 高亮图片
@property (nonatomic, strong, nullable) UIImage *highlightedImage;

/// 是否高亮
@property (nonatomic, assign, getter=isHighlighted) BOOL highlighted;

/// 动画图片数组
@property (nonatomic, copy, nullable) NSArray<UIImage *> *animationImages;

/// 高亮状态动画图片数组
@property (nonatomic, copy, nullable) NSArray<UIImage *> *highlightedAnimationImages;

/// 动画时长
@property (nonatomic, assign) NSTimeInterval animationDuration;

/// 动画重复次数
@property (nonatomic, assign) NSInteger animationRepeatCount;

#pragma mark - SigmobSDAnimatedImageView Compatible API

/// 是否自动播放动画图片，默认 YES
@property (nonatomic, assign) BOOL autoPlayAnimatedImage;

/// 播放速率，默认 1.0
@property (nonatomic, assign) double playbackRate;

/// 开始动画
- (void)startAnimating;

/// 停止动画
- (void)stopAnimating;

/// 是否正在动画
- (BOOL)isAnimating;

@end

NS_ASSUME_NONNULL_END
