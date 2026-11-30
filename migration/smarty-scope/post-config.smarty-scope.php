<?php
// 要加到 docker-config 的 k8s/overlays/prts/post-config.php 末尾（去掉本行以上的 <?php）。见同目录 README.md。

// 微件里 {assign … scope="global"} 的变量只在一次解析内有效。
// 微件靠它计数，保证同一页里样式 / 脚本只输出一次。Smarty 把这类变量存在静态属性 Smarty::$global_tpl_vars，
// 跟着整个 PHP 请求走：一次请求解析多个页面（API purge 带 forcelinkupdate 等）时，第一页以后的页面整段缺失，
// 结果还进解析缓存。这里给 {{#widget:}} 包一层，按 ParserOutput（一次解析一份）分开存。
// 见 prts-skin-migration/migration/smarty-scope/README.md
$wgExtensionFunctions[] = static function () {
    $scopes = new WeakMap();
    // HookContainer::register 注册的排在扩展自己的 ParserFirstCallInit 之后，才盖得掉 Widgets 注册的 widget；
    // 写进 $wgHooks 的排在扩展前面，会被它覆盖
    \MediaWiki\MediaWikiServices::getInstance()->getHookContainer()->register(
        'ParserFirstCallInit',
        static function ($parser) use ($scopes) {
            $parser->setFunctionHook('widget', static function ($parser, ...$args) use ($scopes) {
                $po = $parser->getOutput();
                Smarty::$global_tpl_vars = $scopes[$po] ?? [];
                try {
                    return WidgetRenderer::renderWidget($parser, ...$args);
                } finally {
                    $scopes[$po] = Smarty::$global_tpl_vars;
                    Smarty::$global_tpl_vars = [];
                }
            });
        }
    );
};
