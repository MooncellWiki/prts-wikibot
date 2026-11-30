<?php
// 同一个 PHP 进程里依次解析几个真实页面（模拟一次请求解析多页），数每页原始输出里各微件守卫块出现几次。
// 沙箱里跑：docker cp 到 php 容器，MW_INSTALL_PATH=/srv php maintenance/run.php /tmp/multi_parse.php
use MediaWiki\MediaWikiServices;
use MediaWiki\Title\Title;
require_once getenv( 'MW_INSTALL_PATH' ) . '/maintenance/Maintenance.php';
class MultiParse extends Maintenance {
	public function execute() {
		$s = MediaWikiServices::getInstance();
		$marks = [
			'SkinGallery.script' => '/getElementsByClassName\("charskinbtn-controler"\)/',
			'AkComponents.script' => "/\['skins\.arknights\.components', 'skins\.arknights\.fonts'\]/",
			'AkComponents.style' => '/@keyframes ak-host-reveal/',
			'EnemyDataController.style' => '/\.rankTableCurrent\s*\{/',
			'Collapsible.loader' => '/ext\.gadget\.collapsibleTables/',
		];
		foreach ( [ '时装回廊/时代', '阵地击人手', '鼎丰楼茶室', '魔王', '泥岩(敌方)', '磨难14-20 列王行迹' ] as $t ) {
			$title = Title::newFromText( $t );
			$rev = $s->getRevisionLookup()->getRevisionByTitle( $title );
			$po = $s->getContentRenderer()->getParserOutput( $rev->getContent( 'main' ), $title, $rev,
				ParserOptions::newFromAnon(), [ 'generate-html' => true ] );
			$raw = $po->getRawText();
			$out = [];
			foreach ( $marks as $k => $re ) { $n = preg_match_all( $re, $raw ); if ( $n ) $out[] = "$k=$n"; }
			printf( "%-16s %s\n", $t, implode( ' ', $out ) ?: '(none)' );
		}
	}
}
$maintClass = MultiParse::class;
require_once RUN_MAINTENANCE_IF_MAIN;
