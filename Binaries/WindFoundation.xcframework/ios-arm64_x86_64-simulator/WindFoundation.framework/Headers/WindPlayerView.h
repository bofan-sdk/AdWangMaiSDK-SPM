//
//  WindPlayerView.h
//  WindPlayer
//
// Copyright (c) 2016年 任子丰 ( http://github.com/renzifeng )
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in
// all copies or substantial portions of the Software.
//
// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
// IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
// FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
// AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
// LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
// OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
// THE SOFTWARE.

#import <UIKit/UIKit.h>
#import <WindFoundation/WindPlayerConst.h>

@interface WindPlayerView : UIView

/// player content view.
@property (nonatomic, strong) UIView *playerView;

/// Determines how the content scales to fit the view.
/// 开启模糊背景（enableBlurBackground = YES）时 scalingMode 仍生效：
/// AspectFill / Fill 铺满容器，None / AspectFit 居中等比例缩放。
@property (nonatomic, assign) WindPlayerScalingMode scalingMode;

/// The video size.
@property (nonatomic, assign) CGSize presentationSize;

/// The cover for playerView.
@property (nonatomic, strong, readonly) UIImageView *coverImageView;

/// 是否启用高斯模糊背景，默认 NO（为兼容旧接入方，不影响现有播放行为）。
/// 注：SigmobSDBlurBackgroundImageView 作为新组件默认开启(YES)；
/// 播放器为保证向后兼容，默认关闭，需业务侧显式开启。
/// 未开启时播放器行为与 1.12.16 版本完全一致。
/// 置为 YES 且已注入 backgroundPlayerView 时，底层铺满的背景画面之上叠加模糊层，
/// 主播放视图按 scalingMode 布局在最上层；置为 NO 会移除背景层与模糊层（保留引用，可重新开启）。
@property (nonatomic, assign) BOOL enableBlurBackground;

/// 模糊半径（>= 0，负值按 0 处理），参考范围 0 ~ 40（推荐 10 ~ 30），0 表示无模糊，越大越糊。
/// 默认 20，仅在 enableBlurBackground = YES 时生效。
@property (nonatomic, assign) CGFloat blurRadius;

/// 模糊染色颜色，nil 表示不染色。默认 nil，仅在 enableBlurBackground = YES 时生效。
@property (nonatomic, strong, nullable) UIColor *colorTint;

/// 模糊染色透明度（0 ~ 1，越界自动裁剪），仅当 colorTint 非 nil 时生效。默认 0.2。
@property (nonatomic, assign) CGFloat colorTintAlpha;

/// 背景渲染视图（由引擎层注入，内部管理）。
/// 仅在 enableBlurBackground = YES 时挂载并铺满容器作为模糊底图；置为 nil 会同时清理内部模糊层。
@property (nonatomic, strong) UIView *backgroundPlayerView;

@end
