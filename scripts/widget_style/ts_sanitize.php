<?php
// 用 TemplateStyles 自己的解析器 + 清洗器检查一批 CSS，判断能不能原样放进 sanitized-css 页。
// 在沙箱 php 容器里跑：php maintenance/run.php /tmp/ts_sanitize.php < in.jsonl > out.jsonl
// 输入每行 {"id":…, "css":…}；输出每行 {"id":…, "errors":[[code, line, pos, …]], "value":…}
use MediaWiki\Extension\TemplateStyles\Hooks as TSHooks;
use Wikimedia\CSS\Parser\Parser as CSSParser;
use Wikimedia\CSS\Util as CSSUtil;

require_once getenv( 'MW_INSTALL_PATH' ) . '/maintenance/Maintenance.php';

class TsSanitize extends Maintenance {
	public function execute() {
		$sanitizer = TSHooks::getSanitizer( 'mw-parser-output' );
		while ( ( $line = fgets( STDIN ) ) !== false ) {
			$row = json_decode( $line, true );
			$p = CSSParser::newFromString( $row['css'] );
			$sheet = $p->parseStylesheet();
			$errors = $p->getParseErrors();
			$sanitizer->clearSanitizationErrors();
			$sheet = $sanitizer->sanitize( $sheet );
			$errors = array_merge( $errors, $sanitizer->getSanitizationErrors() );
			$sanitizer->clearSanitizationErrors();
			echo json_encode( [
				'id' => $row['id'],
				'errors' => $errors,
				'value' => CSSUtil::stringify( $sheet, [ 'minify' => false ] ),
			], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES ), "\n";
		}
	}
}

$maintClass = TsSanitize::class;
require_once RUN_MAINTENANCE_IF_MAIN;
