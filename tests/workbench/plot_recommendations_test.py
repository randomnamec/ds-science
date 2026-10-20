import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

STUDIO = Path(__file__).resolve().parents[2] / 'packages/dsh-science-workbench/skills/science-figure-style/plottie'
sys.path.insert(0, str(STUDIO))
import data_recommendations as rec

VOLCANO = 'gene,log2FoldChange,padj\nTP53,2,0.001\nMYC,-1,0.01\nGAPDH,0.1,0.9\n'
MATRIX = 'gene,A1,A2,B1,B2\nG1,1,2,5,6\nG2,2,3,6,7\nG3,3,1,4,8\nG4,8,7,2,3\n'


class RecommendationTest(unittest.TestCase):
    def recommendations(self, text):
        return {r['skill_id']: r for r in rec.analyze(text)['recommendations']}

    def test_results_and_matrices_have_distinct_recommendations(self):
        self.assertEqual(set(self.recommendations(VOLCANO)), {'plot-volcano'})
        self.assertEqual(set(self.recommendations(MATRIX)), {'plot-pca', 'plot-heatmap'})
        self.assertFalse(self.recommendations('id,age,weight,height\na,20,60,170\nb,30,70,180\nc,40,80,190\n'))
        self.assertFalse(self.recommendations('gene,log2FC,padj\nA,no,none\n'))
        self.assertFalse(self.recommendations('gene,log2FC\nA,2\nB,-1\n'))

    def test_supported_result_formats_choose_compatible_layouts(self):
        enrichment = self.recommendations('Description,GeneRatio,p.adjust,Count\nPathA,5/100,0.001,5\nPathB,10/100,0.01,10\n')
        self.assertEqual(set(enrichment), {'plot-enrichment-dot', 'plot-enrichment-bar'})
        summary = self.recommendations('pathway,NES,padj\nPathA,2.1,0.001\nPathB,-1.5,0.02\n')['plot-gsea']
        running = self.recommendations('rank,running_ES\n1,0.1\n2,0.3\n3,-0.1\n')['plot-gsea']
        self.assertEqual(summary['params']['layout'], 'lollipop')
        self.assertEqual(running['params']['layout'], 'classic_running')
        wgcna = self.recommendations('module,trait,cor,pvalue\nblue,Case,0.8,0.001\nturquoise,Case,-0.7,0.002\n')['plot-wgcna']
        self.assertEqual(wgcna['params']['layout'], 'module_trait')
        self.assertIn('plot-heatmap', self.recommendations('gene,sample,value\nG1,A,1\nG1,B,2\nG2,A,3\nG2,B,4\n'))

    def test_both_expression_matrix_orientations_compute_real_pca(self):
        engine = rec.engine('plot-pca')
        records, diag = engine.load_and_validate_data(MATRIX)
        self.assertEqual(len(records), 4)
        self.assertEqual(diag['input_mode'], 'matrix_features_x_samples')
        self.assertTrue(any(abs(r['pc1']) > 0 for r in records))
        text = 'sample,group,G1,G2,G3\nA1,A,1,2,4\nA2,A,2,3,5\nB1,B,7,3,1\nB2,B,8,4,2\n'
        records, diag = engine.load_and_validate_data(text)
        self.assertEqual(diag['input_mode'], 'matrix_samples_x_features')
        self.assertEqual(len(records), 4)

    def test_tokens_preserve_exact_data_and_do_not_fall_back_to_demo(self):
        a = rec.register(VOLCANO, '../deseq.tsv')
        b = rec.register(MATRIX, 'expression.tsv')
        self.assertNotEqual(a['dataset_id'], b['dataset_id'])
        self.assertEqual(a['name'], 'deseq.tsv')
        self.assertNotIn('upload_text', a)
        self.assertEqual(rec.dataset(a['dataset_id'], 'plot-volcano')['render']['upload_text'], VOLCANO)
        self.assertEqual(rec.dataset(b['dataset_id'], 'plot-pca')['render']['upload_text'], MATRIX)
        with self.assertRaises(ValueError):
            rec.dataset(a['dataset_id'], 'plot-pca')
        with patch.object(rec.time, 'time', return_value=time.time() + 3601):
            with self.assertRaises(ValueError):
                rec.dataset(a['dataset_id'], 'plot-volcano')

    def test_limits_and_sampled_data_are_explicit(self):
        for text in ['', 'gene,padj\n', 'gene,gene\na,b\n', 'gene,padj\na,1,2\n', 'a,b\n\0,2\n']:
            with self.assertRaises(ValueError):
                rec.analyze(text)
        text = 'gene,log2FC,padj\n' + ''.join(f'G{i},2,0.01\n' for i in range(520))
        report = rec.register(text)
        self.assertTrue(report['sampled'])
        self.assertEqual(report['checked_rows'], 500)
        self.assertEqual(rec.dataset(report['dataset_id'], 'plot-volcano')['render']['upload_text'], text)


if __name__ == '__main__':
    unittest.main()
