#import "AdWangMaiSDKSupport.h"
#import <TargetConditionals.h>

// 强引用参与运行时查找的静态库成员，分类实现和消息派发沿用原 SDK。
#define WM_LINK(id, symbol) \
    extern const char id __asm__(symbol); \
    __attribute__((used)) static const void *const id##Reference = &id

#if (defined(__arm64__) && !TARGET_OS_SIMULATOR) || (defined(__arm64__) && TARGET_OS_SIMULATOR) || (defined(__x86_64__) && TARGET_OS_SIMULATOR)
WM_LINK(wmLink0, "_OBJC_CLASS_$_AdRespObjModel");
WM_LINK(wmLink1, "_OBJC_CLASS_$_AppBlackConfig");
WM_LINK(wmLink2, "_OBJC_CLASS_$_DisplayAndClickDataReport");
WM_LINK(wmLink3, "_OBJC_CLASS_$_MYCacheTool");
WM_LINK(wmLink4, "_OBJC_CLASS_$_ToolAndConfig");
WM_LINK(wmLink5, "_OBJC_CLASS_$_WangMaiSDKCustomGetNetworkStatus");
WM_LINK(wmLink6, "_OBJC_CLASS_$_WangMaiWeakTimer");
WM_LINK(wmLink7, "_OBJC_CLASS_$_WangMaiWebViewViewController");
WM_LINK(wmLink8, "_OBJC_CLASS_$_XAdAESToolClass");
WM_LINK(wmLink9, "_OBJC_CLASS_$_XAdAdDataRequest");
WM_LINK(wmLink10, "_OBJC_CLASS_$_XAdAppStateManager");
WM_LINK(wmLink11, "_OBJC_CLASS_$_XAdAppStorePageUtils");
WM_LINK(wmLink12, "_OBJC_CLASS_$_XAdBaseAdViewController");
WM_LINK(wmLink13, "_OBJC_CLASS_$_XAdBaseInterstitialAd");
WM_LINK(wmLink14, "_OBJC_CLASS_$_XAdBaseNativeAd");
WM_LINK(wmLink15, "_OBJC_CLASS_$_XAdBaseNativeExpressAd");
WM_LINK(wmLink16, "_OBJC_CLASS_$_XAdBaseRewardedVideoAd");
WM_LINK(wmLink17, "_OBJC_CLASS_$_XAdBaseSplashAd");
WM_LINK(wmLink18, "_OBJC_CLASS_$_XAdBlockOperation");
WM_LINK(wmLink19, "_OBJC_CLASS_$_XAdClickDispatchContext");
WM_LINK(wmLink20, "_OBJC_CLASS_$_XAdCustomIOSSchemeModel");
WM_LINK(wmLink21, "_OBJC_CLASS_$_XAdCustomInterstitialAd");
WM_LINK(wmLink22, "_OBJC_CLASS_$_XAdCustomMethodTool");
WM_LINK(wmLink23, "_OBJC_CLASS_$_XAdCustomNativeAd");
WM_LINK(wmLink24, "_OBJC_CLASS_$_XAdCustomNativeExpressAd");
WM_LINK(wmLink25, "_OBJC_CLASS_$_XAdCustomNativeExpressAdView");
WM_LINK(wmLink26, "_OBJC_CLASS_$_XAdCustomNetWorkingTool");
WM_LINK(wmLink27, "_OBJC_CLASS_$_XAdCustomRewardedVideoAd");
WM_LINK(wmLink28, "_OBJC_CLASS_$_XAdCustomSplashAd");
WM_LINK(wmLink29, "_OBJC_CLASS_$_XAdDataConfiguration");
WM_LINK(wmLink30, "_OBJC_CLASS_$_XAdDeviceMessage");
WM_LINK(wmLink31, "_OBJC_CLASS_$_XAdGZIPToolClass");
WM_LINK(wmLink32, "_OBJC_CLASS_$_XAdH5TemplateConfigUtils");
WM_LINK(wmLink33, "_OBJC_CLASS_$_XAdHandleParams");
WM_LINK(wmLink34, "_OBJC_CLASS_$_XAdInteractionUtils");
WM_LINK(wmLink35, "_OBJC_CLASS_$_XAdInterstitialAd");
WM_LINK(wmLink36, "_OBJC_CLASS_$_XAdInterstitialAdViewController");
WM_LINK(wmLink37, "_OBJC_CLASS_$_XAdLocation");
WM_LINK(wmLink38, "_OBJC_CLASS_$_XAdMMFSHelper");
WM_LINK(wmLink39, "_OBJC_CLASS_$_XAdNativeAd");
WM_LINK(wmLink40, "_OBJC_CLASS_$_XAdNativeAdResponse");
WM_LINK(wmLink41, "_OBJC_CLASS_$_XAdNativeExpressAd");
WM_LINK(wmLink42, "_OBJC_CLASS_$_XAdNativeGestureManager");
WM_LINK(wmLink43, "_OBJC_CLASS_$_XAdPathTool");
WM_LINK(wmLink44, "_OBJC_CLASS_$_XAdPublicMethod");
WM_LINK(wmLink45, "_OBJC_CLASS_$_XAdPushMessageView");
WM_LINK(wmLink46, "_OBJC_CLASS_$_XAdRewardedVideoAd");
WM_LINK(wmLink47, "_OBJC_CLASS_$_XAdRewardedVideoAdViewController");
WM_LINK(wmLink48, "_OBJC_CLASS_$_XAdS2SLoadPreparation");
WM_LINK(wmLink49, "_OBJC_CLASS_$_XAdS2SResponseParser");
WM_LINK(wmLink50, "_OBJC_CLASS_$_XAdSDKDataStore");
WM_LINK(wmLink51, "_OBJC_CLASS_$_XAdSessionManager");
WM_LINK(wmLink52, "_OBJC_CLASS_$_XAdSplashAd");
WM_LINK(wmLink53, "_OBJC_CLASS_$_XAdSplashAdViewController");
WM_LINK(wmLink54, "_OBJC_CLASS_$_XAdThreadPoolManager");
WM_LINK(wmLink55, "_OBJC_CLASS_$_XAdTrackingTapGestureRecognizer");
WM_LINK(wmLink56, "_OBJC_CLASS_$_XAdVideoPlayView");
WM_LINK(wmLink57, "_OBJC_CLASS_$_XAdWMBaseNativeAd");
WM_LINK(wmLink58, "_OBJC_CLASS_$_XAdWMCustomNativeAd");
WM_LINK(wmLink59, "_OBJC_CLASS_$_XAdWMNativeAd");
WM_LINK(wmLink60, "_OBJC_CLASS_$_XAdWMNativeAdData");
WM_LINK(wmLink61, "_OBJC_CLASS_$_XAdWangMaiSDk");
WM_LINK(wmLink62, "_OBJC_CLASS_$_XAdWeakScriptMessageHandler");
WM_LINK(wmLink63, "_OBJC_CLASS_$_XAdWeakTimer");
WM_LINK(wmLink64, "_OBJC_CLASS_$_XAdWebTemplateUtils");
#endif
