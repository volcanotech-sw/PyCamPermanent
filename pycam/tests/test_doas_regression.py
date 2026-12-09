from pycam.doas.cfg import doas_worker, process_settings
import pandas as pd
import numpy as np
import unittest

class TestIfitWorker(unittest.TestCase):

    def test_ifit_regression(self):
        # provide specific settings 
        ils_path = './pycam/doas/calibration/2019-07-03_302nm_ILS.txt'

        doas_worker.load_ils(ils_path)
        doas_worker.corr_light_dilution = True

        doas_worker.load_ld_lookup(process_settings["ld_lookup_1"], fit_num=0)
        doas_worker.load_ld_lookup(process_settings["ld_lookup_2"], fit_num=1)

        # Run doas_worker
        doas_worker.start_processing_threadless()
        # Load output(s) from new run
        # Load gold standard output(s)
        expected_output = pd.read_csv("./pycam/tests/test_data/test_spectra/ifit_test_standard/doas_results_2019-05-29T124401_124412.csv")

        # Compare original and gold standard
        self.assertTrue(all(expected_output["Time"] == doas_worker.results.index))
        # Column densities are compared against each spectrum's own fit error, not as a percentage of the value.
        # Half of the test spectra contain no SO2 (column density smaller than its error), and for values near zero
        # a percentage tolerance is far smaller than the rounding differences between CPUs: OpenBLAS picks a
        # CPU-specific kernel, and different kernels changed these values by up to 38% while the plume spectra
        # changed by at most 0.4%. The largest change seen with any kernel was 0.18 of the fit error.
        # 25% of the fit error is about 1% of the value for the plume spectra, as tight as the old check for them.
        got_cd = np.asarray(doas_worker.results.values, dtype=float)
        expected_cd = expected_output["Column density"].to_numpy(dtype=float)
        expected_err = expected_output["CD error"].to_numpy(dtype=float)
        allowed = 0.25 * expected_err
        difference = np.abs(got_cd - expected_cd)
        too_far = difference > allowed
        report = "\n".join(f"spectrum {i}: got {got_cd[i]:.4e}, expected {expected_cd[i]:.4e}, "
                           f"difference {difference[i]:.3e}, allowed {allowed[i]:.3e}"
                           for i in np.flatnonzero(too_far))
        self.assertFalse(too_far.any(), "Column densities differ by more than 25% of their fit error:\n" + report)

        # Fit errors only move by small fractions between CPUs, so a relative tolerance works for them
        np.testing.assert_allclose(doas_worker.results.fit_errs, expected_err, rtol = 1e-2, equal_nan = True)
        # LDF is not compared: none of the test spectra fall inside the light dilution lookup grid, so the LDF column only
        # reflects the fallback branch in IFitWorker.ld_lookup()